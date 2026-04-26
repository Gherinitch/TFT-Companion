import logging
from datetime import datetime
from database import SessionLocal, Match, Participant, Unit, Trait, Comp, IngestionLog
from riot_api import RiotAPIClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TFTPipeline:
    def __init__(self):
        self.client = RiotAPIClient()

    def determine_carry(self, units: list) -> dict:
        """Heuristic: Carry is heavily weighted by items, then star tier."""
        best_unit = None
        max_score = -1
        
        for u in units:
            items = u.get("itemNames", [])
            tier = u.get("tier", 1)
            # 100 points per item, 10 points per star tier
            score = (len(items) * 100) + (tier * 10)
            
            if score > max_score:
                max_score = score
                best_unit = u
                
        return best_unit

    def generate_signatures(self, active_traits: list, carry: dict):
        """Generates L1, L2, L3 composition signatures."""
        # Normalize and sort active traits by tier, then name
        sorted_traits = sorted(active_traits, key=lambda x: (-x['tier_current'], x['name']))
        traits_str = "_".join([f"{t['name'].split('_')[-1]}_{t['tier_current']}" for t in sorted_traits])
        
        carry_name = carry["character_id"].split('_')[-1] if carry else "None"
        items = sorted(carry.get("itemNames", [])) if carry else []
        items_str = "_".join([item.split('_')[-1] for item in items])
        
        return {
            "l1": traits_str,
            "l2": f"{carry_name}_{traits_str}",
            "l3": f"{carry_name}_{items_str}_{traits_str}"
        }

    async def process_match(self, db, match_id: str, region: str, commit: bool = True):
        """Fetches, normalizes, and stores a match."""
        # Check if match already exists
        if db.query(Match).filter(Match.match_id == match_id).first():
            logger.info(f"Match {match_id} already exists in DB. Skipping.")
            return

        logger.info(f"Processing Match: {match_id}")
        data = await self.client.get_tft_match_details(match_id, region)
        info = data.get("info", {})
        
        # Determine patch (usually derived from game_version)
        game_version = info.get("game_version", "unknown")
        
        db_match = Match(
            match_id=match_id,
            game_datetime=datetime.utcfromtimestamp(info.get("game_datetime", 0) / 1000.0),
            patch_version=game_version,
            region=region
        )
        db.add(db_match)

        for p_data in info.get("participants", []):
            db_participant = Participant(
                match_id=match_id,
                puuid=p_data.get("puuid"),
                placement=p_data.get("placement"),
                level=p_data.get("level"),
                gold_left=p_data.get("gold_left"),
                augments=p_data.get("augments", [])
            )
            db.add(db_participant)
            db.flush() # Get participant ID

            # Process Units
            for u_data in p_data.get("units", []):
                db_unit = Unit(
                    participant_id=db_participant.id,
                    champion_name=u_data.get("character_id"),
                    tier=u_data.get("tier"),
                    items=u_data.get("itemNames", [])
                )
                db.add(db_unit)

            # Process Traits (Only Active)
            active_traits = [t for t in p_data.get("traits", []) if t.get("tier_current", 0) > 0]
            for t_data in active_traits:
                db_trait = Trait(
                    participant_id=db_participant.id,
                    trait_name=t_data.get("name"),
                    tier_current=t_data.get("tier_current"),
                    tier_total=t_data.get("tier_total"),
                    style=t_data.get("style")
                )
                db.add(db_trait)

            # Process Comp Signature
            carry = self.determine_carry(p_data.get("units", []))
            signatures = self.generate_signatures(active_traits, carry)
            
            db_comp = Comp(
                participant_id=db_participant.id,
                signature_l1=signatures["l1"],
                signature_l2=signatures["l2"],
                signature_l3=signatures["l3"],
                carry=carry["character_id"] if carry else None,
                core_items=carry.get("itemNames", []) if carry else []
            )
            db.add(db_comp)

        if commit:
            db.commit()
        logger.info(f"Successfully saved Match: {match_id}")
        return info

    async def run_for_player(self, game_name: str, tag_line: str, count: int = 10, region: str = "americas"):
        """E2E Job to pull matches for a specific player."""
        with SessionLocal() as db:
            log = IngestionLog(
                player_name=f"{game_name}#{tag_line}",
                matches_requested=count,
                status="In Progress"
            )
            db.add(log)
            db.commit()
            db.refresh(log)

            processed = 0
            try:
                puuid = await self.client.get_puuid_by_riot_id(game_name, tag_line, region)
                match_ids = await self.client.get_tft_match_ids(puuid, region, count)
                
                for match_id in match_ids:
                    try:
                        await self.process_match(db, match_id, region, commit=True)
                        processed += 1
                    except Exception as e:
                        db.rollback()
                        logger.error(f"Failed to process match {match_id}: {str(e)}")
                
                log.matches_processed = processed
                log.status = "Completed"
            except Exception as e:
                log.status = f"Failed: {str(e)}"
                logger.error(f"Ingestion failed for {game_name}: {str(e)}")
            finally:
                db.commit()
                await self.client.close()

    async def run_crawler(self, seed_game_name: str, seed_tag_line: str, target_matches: int = 500, region: str = "americas"):
        """Crawls the Riot API using Breadth-First Search to mass-collect matches."""
        with SessionLocal() as db:
            log = IngestionLog(
                player_name=f"CRAWLER (Seed: {seed_game_name})",
                matches_requested=target_matches,
                status="In Progress"
            )
            db.add(log)
            db.commit()
            db.refresh(log)

            try:
                # Map americas -> na1, europe -> euw1 for platform endpoints
                platform = "na1" if region == "americas" else "euw1"
                
                entries = await self.client.get_challenger_league(platform)
                if not entries:
                    log.status = "Failed: No challenger entries found"
                    db.commit()
                    return
                    
                # Get top N players from challenger (sort by league points)
                top_entries = sorted(entries, key=lambda x: x.get("leaguePoints", 0), reverse=True)
                
                puuid_queue = []
                for entry in top_entries[:50]: # take top 50 challengers as seeds
                    try:
                        summoner_id = entry.get("summonerId")
                        if summoner_id:
                            puuid = await self.client.get_puuid_by_summoner_id(summoner_id, platform)
                            if puuid:
                                puuid_queue.append(puuid)
                    except Exception as e:
                        logger.error(f"Failed to get PUUID for challenger {entry.get('summonerId')}: {e}")
                
                visited_puuids = set(puuid_queue)
                processed_matches = set()
                matches_saved = 0

                while puuid_queue and matches_saved < target_matches:
                    current_puuid = puuid_queue.pop(0)
                    
                    try:
                        match_ids = await self.client.get_tft_match_ids(current_puuid, region, count=20)
                        for match_id in match_ids:
                            if match_id in processed_matches: continue
                            processed_matches.add(match_id)

                            # Skip if already in DB, but grab the players to keep the crawler moving!
                            db_match = db.query(Match).filter(Match.match_id == match_id).first()
                            if db_match:
                                for p in db_match.participants:
                                    if p.puuid not in visited_puuids:
                                        visited_puuids.add(p.puuid)
                                        puuid_queue.append(p.puuid)
                                continue
                                
                            # Process match and get info back
                            try:
                                info = await self.process_match(db, match_id, region, commit=False)
                            except Exception as e:
                                db.rollback()
                                logger.error(f"Failed to process match {match_id}: {str(e)}")
                                continue

                            if info:
                                matches_saved += 1
                                log.matches_processed = matches_saved
                                if matches_saved % 10 == 0: # Commit log progress periodically
                                    db.commit()
                                
                                # Add new players from this match to the queue to crawl later
                                for p in info.get("participants", []):
                                    new_puuid = p.get("puuid")
                                    if new_puuid not in visited_puuids:
                                        visited_puuids.add(new_puuid)
                                        puuid_queue.append(new_puuid)

                            if matches_saved >= target_matches:
                                break
                                
                    except Exception as e:
                        logger.error(f"Crawler error on PUUID {current_puuid}: {str(e)}")

                db.commit() # final commit
                log.status = "Completed"
            except Exception as e:
                log.status = f"Failed: {str(e)}"
            finally:
                db.commit()
                await self.client.close()