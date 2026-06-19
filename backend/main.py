"""
FastAPI Backend for Algorithm Benchmarking Platform.
Reuses existing benchmark runner logic and algorithm implementations.
Adds REST API, SQLite storage, suggestion system, regression detection, async jobs, and websockets.
"""

import os
import uuid
import json
import sqlite3
import logging
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect, Request, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Rate limiting
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Import our new engine
from backend.engine import ALGORITHMS, ALGORITHM_METADATA, benchmark_run

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "runs.log")),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("benchmark-api")

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
DB_PATH = os.path.join(os.path.dirname(__file__), "benchmark_results.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    # Adding peak_memory and distribution to the schema
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            algorithm TEXT NOT NULL,
            input_size INTEGER NOT NULL,
            execution_time REAL NOT NULL,
            peak_memory REAL DEFAULT 0,
            distribution TEXT DEFAULT 'random',
            timestamp TEXT NOT NULL
        )
        """
    )
    # Check if peak_memory column exists (for upgrade)
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(results)")
    columns = [col[1] for col in cur.fetchall()]
    if "peak_memory" not in columns:
        conn.execute("ALTER TABLE results ADD COLUMN peak_memory REAL DEFAULT 0")
        conn.execute("ALTER TABLE results ADD COLUMN distribution TEXT DEFAULT 'random'")
    
    conn.commit()
    conn.close()

init_db()

# ---------------------------------------------------------------------------
# FastAPI app & Rate Limiter
# ---------------------------------------------------------------------------
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="AlgoBench API",
    description="REST API for running and analysing sorting/searching algorithm benchmarks",
    version="2.0.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# In-memory Job State & Websocket Manager
# ---------------------------------------------------------------------------
JOBS = {}  # run_id -> dict of status

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, run_id: str):
        await websocket.accept()
        if run_id not in self.active_connections:
            self.active_connections[run_id] = []
        self.active_connections[run_id].append(websocket)

    def disconnect(self, websocket: WebSocket, run_id: str):
        if run_id in self.active_connections:
            self.active_connections[run_id].remove(websocket)

    async def broadcast(self, run_id: str, message: dict):
        if run_id in self.active_connections:
            for connection in self.active_connections[run_id]:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass

manager = ConnectionManager()

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CustomAlgorithm(BaseModel):
    name: str
    code: str

class BenchmarkRequest(BaseModel):
    algorithms: List[str] = Field(default=["bubble", "quick"])
    sizes: List[int] = Field(default=[100, 500, 1000])
    custom_algorithms: List[CustomAlgorithm] = []
    distribution: str = "random" # random, sorted, reverse, nearly_sorted
    runs: int = 3
    timeout: int = 30 # seconds per run

class BenchmarkResult(BaseModel):
    algorithm: str
    input_size: int
    execution_time: float
    peak_memory: float = 0.0
    regression: bool = False
    regression_pct: Optional[float] = None
    status: str = "success"
    error: Optional[str] = None

class BenchmarkResponse(BaseModel):
    run_id: str
    timestamp: str
    results: List[BenchmarkResult]
    suggestions: List[dict]

# ---------------------------------------------------------------------------
# Async Background Worker
# ---------------------------------------------------------------------------
async def run_benchmark_job(run_id: str, req: BenchmarkRequest):
    timestamp = datetime.utcnow().isoformat()
    JOBS[run_id] = {"status": "running", "progress": 0, "total": len(req.algorithms) + len(req.custom_algorithms) * len(req.sizes), "results": []}
    
    total_tasks = (len(req.algorithms) + len(req.custom_algorithms)) * len(req.sizes)
    completed_tasks = 0
    results = []
    
    # Run built-in algorithms
    for algo_name in req.algorithms:
        if algo_name not in ALGORITHMS:
            continue
        for size in req.sizes:
            if size > 50000: # hard cap
                size = 50000
                
            # Run in threadpool to not block asyncio event loop
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(None, benchmark_run, algo_name, None, size, req.distribution, req.runs, req.timeout)
            
            result_dict = {
                "algorithm": algo_name,
                "input_size": size,
                "execution_time": res["execution_time"] if res["status"] == "success" else -1,
                "peak_memory": res["peak_memory"] if res["status"] == "success" else -1,
                "status": res["status"],
                "error": res.get("error")
            }
            results.append(result_dict)
            completed_tasks += 1
            await manager.broadcast(run_id, {"type": "progress", "progress": int((completed_tasks / total_tasks) * 100), "latest_result": result_dict})

    # Run custom algorithms
    for custom in req.custom_algorithms:
        for size in req.sizes:
            if size > 50000: size = 50000
            
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(None, benchmark_run, custom.name, custom.code, size, req.distribution, req.runs, req.timeout)
            
            result_dict = {
                "algorithm": custom.name,
                "input_size": size,
                "execution_time": res["execution_time"] if res["status"] == "success" else -1,
                "peak_memory": res["peak_memory"] if res["status"] == "success" else -1,
                "status": res["status"],
                "error": res.get("error")
            }
            results.append(result_dict)
            completed_tasks += 1
            await manager.broadcast(run_id, {"type": "progress", "progress": int((completed_tasks / total_tasks) * 100), "latest_result": result_dict})

    # Save to SQLite
    conn = get_db()
    for r in results:
        if r["status"] == "success":
            conn.execute(
                "INSERT INTO results (run_id, algorithm, input_size, execution_time, peak_memory, distribution, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (run_id, r["algorithm"], r["input_size"], r["execution_time"], r["peak_memory"], req.distribution, timestamp),
            )
    conn.commit()
    conn.close()

    # Generate suggestions
    valid_results = [r for r in results if r["status"] == "success"]
    previous = get_previous_run_results(run_id)
    suggestions = generate_suggestions(valid_results, previous)
    
    # Regressions
    prev_map = { (p["algorithm"], p["input_size"]): p["execution_time"] for p in previous }
    for r in results:
        key = (r["algorithm"], r["input_size"])
        r["regression"] = False
        r["regression_pct"] = None
        if key in prev_map and prev_map[key] > 0 and r["execution_time"] > 0:
            pct = ((r["execution_time"] - prev_map[key]) / prev_map[key]) * 100
            if pct > 20:
                r["regression"] = True
                r["regression_pct"] = round(pct, 1)

    final_response = {
        "run_id": run_id,
        "timestamp": timestamp,
        "results": results,
        "suggestions": suggestions
    }
    
    JOBS[run_id] = {"status": "completed", "data": final_response}
    await manager.broadcast(run_id, {"type": "completed", "data": final_response})

# ---------------------------------------------------------------------------
# Suggestion engine
# ---------------------------------------------------------------------------
import math
def generate_suggestions(results: List[dict], previous_results: List[dict]) -> List[dict]:
    suggestions = []
    by_algo = {}
    for r in results:
        by_algo.setdefault(r["algorithm"], []).append(r)

    prev_by_algo = {}
    for r in previous_results:
        prev_by_algo.setdefault(r["algorithm"], []).append(r)

    algo_names = list(by_algo.keys())

    if len(algo_names) >= 2:
        for i in range(len(algo_names)):
            for j in range(i + 1, len(algo_names)):
                a, b = algo_names[i], algo_names[j]
                a_times = {r["input_size"]: r["execution_time"] for r in by_algo[a]}
                b_times = {r["input_size"]: r["execution_time"] for r in by_algo[b]}
                common_sizes = sorted(set(a_times.keys()) & set(b_times.keys()))
                if not common_sizes:
                    continue
                a_total = sum(a_times[s] for s in common_sizes)
                b_total = sum(b_times[s] for s in common_sizes)
                if a_total > 0 and b_total > 0:
                    ratio = a_total / b_total
                    if ratio > 2:
                        suggestions.append({"type": "performance", "severity": "warning", "title": f"{a.title()} is significantly slower", "message": f"{a.title()} took {ratio:.1f}x longer than {b.title()} overall.", "icon": "⚡"})
                    elif ratio < 0.5:
                        suggestions.append({"type": "performance", "severity": "warning", "title": f"{b.title()} is significantly slower", "message": f"{b.title()} took {1/ratio:.1f}x longer than {a.title()} overall.", "icon": "⚡"})

    for algo, runs in by_algo.items():
        sorted_runs = sorted(runs, key=lambda r: r["input_size"])
        if len(sorted_runs) >= 2:
            sizes = [r["input_size"] for r in sorted_runs]
            times = [r["execution_time"] for r in sorted_runs]

            if sizes[-1] > sizes[0] and times[-1] > 0 and times[0] > 0:
                size_ratio = sizes[-1] / sizes[0]
                time_ratio = times[-1] / times[0]

                if time_ratio > 0:
                    try:
                        exponent = math.log(time_ratio) / math.log(size_ratio)
                    except:
                        exponent = 1.0

                    if exponent > 1.8:
                        suggestions.append({"type": "scaling", "severity": "warning", "title": f"{algo.title()} shows quadratic scaling", "message": f"Execution time grows as ~O(n^{exponent:.1f}).", "icon": "📈"})
                    elif exponent <= 1.5:
                        suggestions.append({"type": "scaling", "severity": "success", "title": f"{algo.title()} scales efficiently", "message": f"Execution time grows as ~O(n^{exponent:.1f}).", "icon": "✅"})

    # Regressions
    for algo, runs in by_algo.items():
        prev_runs = prev_by_algo.get(algo, [])
        prev_map = {r["input_size"]: r["execution_time"] for r in prev_runs}
        for r in runs:
            prev_time = prev_map.get(r["input_size"])
            if prev_time and prev_time > 0:
                pct_change = ((r["execution_time"] - prev_time) / prev_time) * 100
                if pct_change > 20:
                    suggestions.append({"type": "regression", "severity": "error", "title": f"Performance regression: {algo.title()}", "message": f"Size {r['input_size']}: time increased by {pct_change:.1f}%.", "icon": "🔴"})

    if not suggestions:
        suggestions.append({"type": "info", "severity": "success", "title": "All looking good!", "message": "No issues detected.", "icon": "🎉"})

    return suggestions

def get_previous_run_results(current_run_id: str) -> List[dict]:
    conn = get_db()
    row = conn.execute("SELECT DISTINCT run_id FROM results WHERE run_id != ? ORDER BY timestamp DESC LIMIT 1", (current_run_id,)).fetchone()
    if not row:
        conn.close()
        return []
    prev_run_id = row["run_id"]
    rows = conn.execute("SELECT algorithm, input_size, execution_time FROM results WHERE run_id = ?", (prev_run_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/algorithms")
def list_algorithms():
    return list(ALGORITHMS.keys())

@app.get("/algorithms/metadata")
def get_algorithm_metadata():
    return ALGORITHM_METADATA

@app.post("/run-benchmark")
@limiter.limit("10/minute")
def trigger_benchmark(req: BenchmarkRequest, request: Request, background_tasks: BackgroundTasks):
    """Trigger an async benchmark job and return job_id immediately."""
    # Input size hard cap
    if any(s > 50000 for s in req.sizes):
        # We can auto-cap or return an error. Let's return a nice error.
        raise HTTPException(status_code=400, detail="Maximum input size allowed is 50,000 to prevent server hangs.")
    
    run_id = str(uuid.uuid4())[:8]
    background_tasks.add_task(run_benchmark_job, run_id, req)
    return {"run_id": run_id, "status": "queued", "message": "Connect to /ws/benchmark/{run_id} for live updates or poll /status/{run_id}"}

@app.get("/status/{run_id}")
def get_job_status(run_id: str):
    if run_id not in JOBS:
        # Check if it's already in DB
        conn = get_db()
        rows = conn.execute("SELECT * FROM results WHERE run_id = ?", (run_id,)).fetchall()
        conn.close()
        if rows:
            return {"status": "completed", "message": "Run finished and stored in DB. Use /results/{run_id} to view."}
        raise HTTPException(status_code=404, detail="Job not found")
    return JOBS[run_id]

@app.websocket("/ws/benchmark/{run_id}")
async def websocket_endpoint(websocket: WebSocket, run_id: str):
    await manager.connect(websocket, run_id)
    try:
        while True:
            await websocket.receive_text() # Keep connection open
    except WebSocketDisconnect:
        manager.disconnect(websocket, run_id)

@app.get("/results")
def get_results():
    conn = get_db()
    row = conn.execute("SELECT DISTINCT run_id FROM results ORDER BY timestamp DESC LIMIT 1").fetchone()
    if not row:
        conn.close()
        return {"message": "No results yet", "results": []}
    run_id = row["run_id"]
    rows = conn.execute("SELECT algorithm, input_size, execution_time, peak_memory, timestamp FROM results WHERE run_id = ? ORDER BY input_size", (run_id,)).fetchall()
    conn.close()
    return {"run_id": run_id, "results": [dict(r) for r in rows]}

@app.get("/results/{run_id}")
def get_results_by_id(run_id: str):
    conn = get_db()
    rows = conn.execute("SELECT algorithm, input_size, execution_time, peak_memory, timestamp FROM results WHERE run_id = ? ORDER BY input_size", (run_id,)).fetchall()
    conn.close()
    if not rows:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"run_id": run_id, "results": [dict(r) for r in rows]}

@app.get("/compare")
def compare_algorithms(algo: List[str] = Query(...)):
    conn = get_db()
    row = conn.execute("SELECT DISTINCT run_id FROM results ORDER BY timestamp DESC LIMIT 1").fetchone()
    if not row:
        conn.close()
        return {"message": "No results yet", "comparison": []}
    run_id = row["run_id"]
    placeholders = ",".join("?" for _ in algo)
    rows = conn.execute(f"SELECT algorithm, input_size, execution_time FROM results WHERE run_id = ? AND algorithm IN ({placeholders}) ORDER BY input_size", (run_id, *algo)).fetchall()
    conn.close()
    pivot = {}
    for r in rows:
        size = r["input_size"]
        if size not in pivot:
            pivot[size] = {"input_size": size}
        pivot[size][r["algorithm"]] = r["execution_time"]
    return {"run_id": run_id, "algorithms": algo, "comparison": list(pivot.values())}

@app.get("/suggestions")
def get_suggestions():
    conn = get_db()
    row = conn.execute("SELECT DISTINCT run_id FROM results ORDER BY timestamp DESC LIMIT 1").fetchone()
    if not row:
        conn.close()
        return {"suggestions": []}
    run_id = row["run_id"]
    rows = conn.execute("SELECT algorithm, input_size, execution_time FROM results WHERE run_id = ?", (run_id,)).fetchall()
    current = [dict(r) for r in rows]
    prev_row = conn.execute("SELECT DISTINCT run_id FROM results WHERE run_id != ? ORDER BY timestamp DESC LIMIT 1", (run_id,)).fetchone()
    previous = []
    if prev_row:
        prev_rows = conn.execute("SELECT algorithm, input_size, execution_time FROM results WHERE run_id = ?", (prev_row["run_id"],)).fetchall()
        previous = [dict(r) for r in prev_rows]
    conn.close()
    return {"run_id": run_id, "suggestions": generate_suggestions(current, previous)}

@app.get("/history")
def get_history():
    conn = get_db()
    rows = conn.execute("SELECT run_id, distribution, MIN(timestamp) as timestamp, COUNT(*) as points FROM results GROUP BY run_id ORDER BY timestamp DESC LIMIT 20").fetchall()
    conn.close()
    return {"runs": [dict(r) for r in rows]}

@app.post("/tournament")
@limiter.limit("5/minute")
def tournament(request: Request, background_tasks: BackgroundTasks):
    """Run all algorithms head-to-head on a standard medium dataset."""
    req = BenchmarkRequest(
        algorithms=list(ALGORITHMS.keys()),
        sizes=[1000, 5000],
        distribution="random",
        runs=3,
        timeout=30
    )
    run_id = "tourney_" + str(uuid.uuid4())[:6]
    background_tasks.add_task(run_benchmark_job, run_id, req)
    return {"run_id": run_id, "status": "queued"}

@app.get("/health")
def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}
