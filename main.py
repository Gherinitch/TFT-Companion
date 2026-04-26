from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from database import SessionLocal, init_db, IngestionLog
from pipeline import TFTPipeline
from analytics import TFTAnalytics

scheduler = AsyncIOScheduler()

async def scheduled_crawl():
    print("Running scheduled TFT crawler...")
    pipeline = TFTPipeline()
    # ZBROJS0N is a known top challenger player to use as a seed
    await pipeline.run_crawler("ZBROJS0N", "EUW", 1000, "europe")

@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(scheduled_crawl, 'interval', hours=12, id='scheduled_crawl', name='scheduled_crawl')
    scheduler.start()
    yield
    scheduler.shutdown()

app = FastAPI(title="TFT Analytics API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"message": f"Internal server error: {str(exc)}"},
    )

# Initialize database tables
init_db()

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

import os
from fastapi.staticfiles import StaticFiles

if os.path.isdir("frontend/dist"):
    app.mount("/assets", StaticFiles(directory="frontend/dist/assets"), name="assets")

@app.get("/")
def serve_dashboard():
    """Serves the built frontend dashboard."""
    if os.path.exists("frontend/dist/index.html"):
        return FileResponse("frontend/dist/index.html")
    return HTMLResponse("<h1>Frontend not built</h1><p>Run <code>cd frontend && npm install && npm run build</code> to build the UI, or <code>npm run dev</code> to run the dev server.</p>")

@app.get("/logs")
def get_ingestion_logs(db: Session = Depends(get_db)):
    """Returns the latest ingestion logs."""
    logs = db.query(IngestionLog).order_by(IngestionLog.timestamp.desc()).limit(50).all()
    return {"data": logs}

@app.get("/analytics/filters")
def get_filters(db: Session = Depends(get_db)):
    """Returns available patches and regions for filtering."""
    analytics = TFTAnalytics(db)
    return {"data": analytics.get_available_filters()}

@app.get("/analytics/matches")
def get_recent_matches(db: Session = Depends(get_db)):
    """Returns the latest matches."""
    from database import Match
    matches = db.query(Match).order_by(Match.game_datetime.desc()).limit(50).all()
    return {"data": [
        {
            "match_id": m.match_id, 
            "patch": m.patch_version, 
            "region": m.region, 
            "datetime": m.game_datetime.isoformat() if m.game_datetime else None
        } 
        for m in matches
    ]}

@app.post("/ingest/player")
def ingest_player_data(
    game_name: str, 
    tag_line: str, 
    region: str = "americas", 
    count: int = 10,
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Triggers an async background job to fetch and process match data for a player."""
    pipeline = TFTPipeline()
    background_tasks.add_task(pipeline.run_for_player, game_name, tag_line, count, region)
    return {"message": f"Ingestion started for {game_name}#{tag_line}. Processing {count} matches in the background."}

@app.post("/ingest/crawl")
def start_crawler(
    seed_game_name: str, 
    seed_tag_line: str, 
    region: str = "americas", 
    target_matches: int = 500,
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Triggers the BFS Crawler to mass-collect matches starting from a seed player."""
    pipeline = TFTPipeline()
    background_tasks.add_task(pipeline.run_crawler, seed_game_name, seed_tag_line, target_matches, region)
    return {"message": f"Crawler started. Targeting {target_matches} matches."}

@app.get("/analytics/comps")
def get_comp_tier_list(
    level: str = "l2", 
    min_games: int = 2, 
    skip: int = 0,
    limit: int = 50, 
    patch: str = None,
    region: str = None,
    db: Session = Depends(get_db)
):
    """
    Returns aggregated stats for compositions.
    - level: 'l1' (Traits), 'l2' (Carry + Traits), 'l3' (Carry + Items + Traits)
    """
    if level not in ["l1", "l2", "l3"]:
        raise HTTPException(status_code=400, detail="Level must be l1, l2, or l3")
        
    analytics = TFTAnalytics(db)
    results = analytics.get_top_comps(
        signature_level=level, 
        min_games=min_games, 
        skip=skip,
        limit=limit, 
        patch=patch, 
        region=region
    )
    return {"data": results}

@app.get("/analytics/augments")
def get_comp_augments(
    comp_signature: str,
    level: str = "l2",
    min_picks: int = 2,
    db: Session = Depends(get_db)
):
    """Returns the best performing augments for a specific composition."""
    analytics = TFTAnalytics(db)
    results = analytics.get_augment_stats_for_comp(comp_signature, level, min_picks)
    return {"data": results}

@app.get("/analytics/comp_details")
def get_comp_details(
    comp_signature: str,
    level: str = "l2",
    db: Session = Depends(get_db)
):
    """Returns the core champions, flex options, and strategic insights."""
    analytics = TFTAnalytics(db)
    results = analytics.get_comp_details(comp_signature, level)
    return {"data": results}

@app.get("/system/scheduler")
def get_scheduler_jobs():
    """Returns the status of all APScheduler jobs."""
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "pending": job.pending
        })
    return {"data": jobs}