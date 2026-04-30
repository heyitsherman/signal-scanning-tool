import os
import yaml
import asyncio
import threading
from glob import glob
from datetime import datetime
from fastapi import FastAPI, BackgroundTasks, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from dotenv import load_dotenv

from backend.models import ConfigSettings, ArticleData
from backend.logger import app_logger
from backend.collector import collect_from_source
from backend.analyzer import run_pass_1_relevance_check, run_pass_2_full_analysis
from backend.writer import write_markdown

load_dotenv()

app = FastAPI()

class AppState:
    running = False
    last_run = None
    signals_found = 0
    cancel_requested = False

state = AppState()

# Load config
def load_config() -> dict:
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_skill() -> str:
    with open("skill.md", "r", encoding="utf-8") as f:
        return f.read()

def load_seen_urls(filepath: str) -> set[str]:
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def append_seen_url(filepath: str, url: str):
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(f"{url}\n")
        
from apscheduler.schedulers.background import BackgroundScheduler
scheduler = BackgroundScheduler()

def perform_collection_run():
    if state.running:
        app_logger.add("info", "Run already in progress, skipping.")
        return
        
    state.running = True
    state.cancel_requested = False
    state.signals_found = 0
    app_logger.add("info", "Starting collection run...")

    try:
        conf_dict = load_config()
        config = ConfigSettings(**conf_dict)
        skill_text = load_skill()
        seen_urls = load_seen_urls(config.seen_urls_file)
        
        for source in config.sources:
            if state.cancel_requested:
                app_logger.add("info", "Collection run stopped by user")
                break
            try:
                articles = collect_from_source(source, seen_urls)
                for article in articles:
                    if state.cancel_requested:
                        app_logger.add("info", "Collection run stopped by user (during articles)")
                        break
                        
                    # After Pass 1, we add URL to seen regardless of outcome
                    if article.url in seen_urls:
                        continue
                        
                    app_logger.add("info", f"Checking relevance: {article.title}")
                    is_relevant, reason = run_pass_1_relevance_check(
                        article, skill_text, config.models.relevance_check, config.mock_mode
                    )
                    
                    # Mark seen
                    seen_urls.add(article.url)
                    append_seen_url(config.seen_urls_file, article.url)
                    
                    if not is_relevant:
                        app_logger.add("info", f"[REJECTED] {article.title} - {reason}")
                        continue
                        
                    app_logger.add("info", f"[RELEVANT] {article.title} - {reason}")
                    app_logger.add("info", f"Running full analysis on {article.title}...")
                    
                    analysis = run_pass_2_full_analysis(
                        article, skill_text, config.models.full_analysis, config.mock_mode
                    )
                    
                    if analysis:
                        path = write_markdown(article, analysis, config.output_path)
                        state.signals_found += 1
                        app_logger.add("info", f"[SAVED] {article.title} -> {path}")
                        
            except Exception as e:
                app_logger.add("error", f"Error processing source {source.name}: {e}")
                
        app_logger.add("info", f"Collection run complete. Signals found: {state.signals_found}")
    except Exception as e:
        app_logger.add("error", f"Critical error in collection run: {e}")
    finally:
        state.running = False
        state.last_run = datetime.now().isoformat()

@app.on_event("startup")
def startup_event():
    conf_dict = load_config()
    schedule_str = conf_dict.get("schedule", "0 8 * * *")
    # Basic parsing of standard cron format: min hr dom mon dow
    parts = schedule_str.split()
    if len(parts) == 5:
        minute, hour, dom, month, dow = parts
        scheduler.add_job(
            perform_collection_run, 
            'cron', 
            minute=minute, hour=hour, day=dom, month=month, day_of_week=dow
        )
        scheduler.start()
        app_logger.add("info", f"Started scheduler with cron: {schedule_str}")

@app.get("/")
def get_dashboard():
    with open("frontend/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/api/status")
def get_status():
    return {
        "running": state.running,
        "last_run": state.last_run,
        "signals_found": state.signals_found
    }

@app.post("/api/run")
def trigger_run(background_tasks: BackgroundTasks):
    if state.running:
        return {"status": "already running"}
    thread = threading.Thread(target=perform_collection_run)
    thread.start()
    return {"status": "started"}

@app.post("/api/stop")
def stop_run():
    if state.running:
        state.cancel_requested = True
        return {"status": "stopping"}
    return {"status": "not running"}

@app.get("/api/signals")
def list_signals():
    conf_dict = load_config()
    base_path = conf_dict.get("output_path", "./outputs")
    signals = []
    
    # glob all markdown files
    for filepath in glob(f"{base_path}/**/*.md", recursive=True):
        basename = os.path.basename(filepath)
        date_folder = os.path.basename(os.path.dirname(filepath))
        
        # Read a bit to find title and source from frontmatter
        title = basename
        source = "Unknown"
        date_pub = "Unknown"
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
                import re
                tmatch = re.search(r'^title:\s*"(.*?)"', content, re.MULTILINE)
                smatch = re.search(r'^source:\s*"(.*?)"', content, re.MULTILINE)
                dmatch = re.search(r'^published_at:\s*"(.*?)"', content, re.MULTILINE)
                if tmatch: title = tmatch.group(1)
                if smatch: source = smatch.group(1)
                if dmatch: date_pub = dmatch.group(1)
        except Exception:
            pass
            
        signals.append({
            "filename": basename,
            "title": title,
            "source": source,
            "date": date_pub,
            "path": filepath,
            "date_folder": date_folder,
            "slug": basename.replace('.md', '')
        })
        
    # Sort descending by date
    signals.sort(key=lambda x: x["date_folder"] + x["slug"], reverse=True)
    return signals

@app.get("/api/signal/{date_folder}/{slug}")
def get_signal(date_folder: str, slug: str):
    conf_dict = load_config()
    base_path = conf_dict.get("output_path", "./outputs")
    filepath = os.path.join(base_path, date_folder, f"{slug}.md")
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="Not Found", status_code=404)

@app.get("/api/config")
def get_config_endpoint():
    return load_config()

@app.post("/api/config")
async def save_config(request: Request):
    data = await request.json()
    with open("config.yaml", "w", encoding="utf-8") as f:
        yaml.dump(data, f, sort_keys=False)
    # Reload scheduler
    schedule_str = data.get("schedule", "0 8 * * *")
    parts = schedule_str.split()
    if len(parts) == 5:
        minute, hour, dom, month, dow = parts
        scheduler.remove_all_jobs()
        scheduler.add_job(
            perform_collection_run, 
            'cron', 
            minute=minute, hour=hour, day=dom, month=month, day_of_week=dow
        )
    return {"status": "saved"}

@app.get("/api/skill")
def get_skill_endpoint():
    return {"content": load_skill()}

@app.post("/api/skill")
async def save_skill(request: Request):
    data = await request.json()
    with open("skill.md", "w", encoding="utf-8") as f:
        f.write(data.get("content", ""))
    return {"status": "saved"}

@app.get("/api/logs")
async def stream_logs():
    return StreamingResponse(app_logger.get_stream(), media_type="text/event-stream")
