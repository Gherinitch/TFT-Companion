from sqlalchemy import func, case, desc, Float
from sqlalchemy.orm import Session
from database import Participant, Comp, Match, Unit

class TFTAnalytics:
    def __init__(self, db_session: Session):
        self.db = db_session

    def get_available_filters(self):
        """Returns unique patches and regions currently in the database."""
        patches = [r[0] for r in self.db.query(Match.patch_version).distinct().all() if r[0]]
        regions = [r[0] for r in self.db.query(Match.region).distinct().all() if r[0]]
        return {"patches": patches, "regions": regions}

    def get_top_comps(self, signature_level: str = "l2", min_games: int = 5, skip: int = 0, limit: int = 20, patch: str = None, region: str = None):
        """
        Calculates win rate, top 4 rate, and average placement for compositions.
        """
        sig_column = getattr(Comp, f"signature_{signature_level}")
        
        total_games_expr = func.count(Comp.id)
        avg_placement_expr = func.avg(Participant.placement)
        
        # 1.0 = Win, 0.0 = Loss
        win_rate_expr = func.sum(case((Participant.placement == 1, 1), else_=0)) / func.cast(total_games_expr, Float)
        
        # 1.0 = Top 4, 0.0 = Bot 4
        top4_rate_expr = func.sum(case((Participant.placement <= 4, 1), else_=0)) / func.cast(total_games_expr, Float)

        query = self.db.query(
            sig_column.label("comp_signature"),
            total_games_expr.label("total_games"),
            avg_placement_expr.label("avg_placement"),
            win_rate_expr.label("win_rate"),
            top4_rate_expr.label("top4_rate"),
            func.max(Comp.carry).label("carry_id")
        ).join(
            Participant, Comp.participant_id == Participant.id
        )

        # Apply Optional Filters
        if patch or region:
            query = query.join(Match, Participant.match_id == Match.match_id)
            if patch:
                query = query.filter(Match.patch_version == patch)
            if region:
                query = query.filter(Match.region == region)

        results = query.group_by(
            sig_column
        ).having(
            total_games_expr >= min_games
        ).order_by(
            desc("top4_rate"), desc("total_games")
        ).offset(skip).limit(limit).all()

        return [
            {
                "signature": row.comp_signature,
                "carry_id": row.carry_id,
                "total_games": row.total_games,
                "avg_placement": round(row.avg_placement, 2),
                "win_rate": round(row.win_rate * 100, 2),
                "top4_rate": round(row.top4_rate * 100, 2)
            }
            for row in results
        ]

    def get_augment_stats_for_comp(self, comp_signature: str, signature_level: str = "l2", min_picks: int = 3):
        """Calculates which augments perform best with a specific composition."""
        sig_column = getattr(Comp, f"signature_{signature_level}")
        
        augment_expr = func.jsonb_array_elements_text(Participant.augments).label("augment")
        picks_expr = func.count().label("picks")
        avg_placement_expr = func.avg(Participant.placement).label("avg_placement")
        win_rate_expr = (func.sum(case((Participant.placement == 1, 1), else_=0)) / func.cast(func.count(), Float)).label("win_rate")

        results = self.db.query(
            augment_expr,
            picks_expr,
            avg_placement_expr,
            win_rate_expr
        ).join(
            Comp, Comp.participant_id == Participant.id
        ).filter(
            sig_column == comp_signature
        ).group_by(
            "augment"
        ).having(
            picks_expr >= min_picks
        ).all()

        final_stats = []
        for row in results:
            clean_aug = row.augment.split('_')[-1] if '_' in row.augment else row.augment
            final_stats.append({
                "augment": clean_aug,
                "augment_id": row.augment,
                "picks": row.picks,
                "avg_placement": round(row.avg_placement, 2),
                "win_rate": round(row.win_rate * 100, 2)
            })
        
        return sorted(final_stats, key=lambda x: x['avg_placement'])

    def get_comp_details(self, comp_signature: str, signature_level: str = "l2"):
        """Gets core units, flex units, and heuristic reasoning for a comp."""
        sig_column = getattr(Comp, f"signature_{signature_level}")
        
        total_boards = self.db.query(func.count(Participant.id)).join(
            Comp, Comp.participant_id == Participant.id
        ).filter(sig_column == comp_signature).scalar()
        
        if not total_boards: return None
        
        unit_counts_query = self.db.query(
            Unit.champion_name,
            func.count(Unit.id).label("count")
        ).join(
            Participant, Unit.participant_id == Participant.id
        ).join(
            Comp, Comp.participant_id == Participant.id
        ).filter(
            sig_column == comp_signature
        ).group_by(
            Unit.champion_name
        ).all()
        
        unit_counts = {}
        for row in unit_counts_query:
            name = row.champion_name.split('_')[-1]
            unit_counts[name] = unit_counts.get(name, 0) + row.count
            
        carry_query = self.db.query(Comp.carry).filter(
            sig_column == comp_signature
        ).filter(Comp.carry.isnot(None)).first()
        carry_name = carry_query.carry.split('_')[-1] if carry_query and carry_query.carry else None
        
        core_units = []
        flex_units = []
        for unit, count in sorted(unit_counts.items(), key=lambda x: -x[1]):
            freq = count / total_boards
            if freq >= 0.65:
                core_units.append(unit)
            elif freq >= 0.15 and unit not in core_units:
                flex_units.append(unit)
        
        carry_display = carry_name if carry_name else "the main carry"
        traits = [t for t in comp_signature.split('_') if not t.isdigit() and t != carry_display]
        main_trait = traits[-1] if traits else "its core synergies"
        
        reasoning = f"This composition heavily relies on {carry_display} to output primary damage, utilizing the {main_trait} synergy to stall the board or amplify stats. Flex units are typically slotted in based on the lobby damage profile or whatever you 2-star first."
        
        return {
            "core_units": core_units[:8],
            "flex_units": flex_units[:5],
            "carry": carry_display,
            "reasoning": reasoning
        }