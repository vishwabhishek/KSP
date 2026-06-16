"""
KSP Crime Analytics Platform — FastAPI Main Entry Point v2
Includes: Rate limiting, Audit logging, Infra health checks
"""

from dotenv import load_dotenv
import os
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.auth_utils import RoleChecker

BASE_DIR = Path(__file__).parent.parent
DB_PATH  = BASE_DIR / "data" / "crime.db"

# ── Rate limiter ───────────────────────────────────────────────────────────────
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)

# ── Import routes ──────────────────────────────────────────────────────────────
from backend.routes.chat      import router as chat_router
from backend.routes.analytics import router as analytics_router
from backend.routes.network   import router as network_router
from backend.routes.profiling import router as profiling_router
from backend.routes.forecast  import router as forecast_router
from backend.routes.auth      import router as auth_router


# ══════════════════════════════════════════════════════════════════════════════
# Audit log table
# ══════════════════════════════════════════════════════════════════════════════

def _init_audit_table() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT    NOT NULL,
            endpoint    TEXT    NOT NULL,
            method      TEXT    NOT NULL,
            client_ip   TEXT,
            query       TEXT,
            response_ms INTEGER,
            status_code INTEGER,
            username    TEXT,
            sources     TEXT
        )
    """)
    # Add new columns if table already existed without them
    try:
        conn.execute("ALTER TABLE audit_log ADD COLUMN username TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute("ALTER TABLE audit_log ADD COLUMN sources TEXT")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()
    print("✅ Audit log table ready (extended)")



def _init_user_table() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id       TEXT PRIMARY KEY,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role          TEXT NOT NULL,
            created_at    TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()
    print("✅ Users table ready")


# ══════════════════════════════════════════════════════════════════════════════
# Startup lifespan
# ══════════════════════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 KSP Intelligence Platform v2 starting ...")
    _init_audit_table()
    _init_user_table()

    # Warm up RAG engine (Qdrant + embeddings)
    try:
        from backend.rag.engine import warmup
        warmup()
    except Exception as e:
        print(f"⚠️  RAG warmup failed (non-fatal): {e}")

    # Warm up Redis memory
    try:
        from backend.rag.memory import _get_redis
        _get_redis()
    except Exception as e:
        print(f"⚠️  Redis warmup failed (non-fatal): {e}")

    # Seed Neo4j if needed (async, non-blocking)
    try:
        from backend.db.seed_neo4j import _get_driver, _print_stats
        _get_driver()
        _print_stats()
    except Exception as e:
        print(f"⚠️  Neo4j not available (non-fatal): {e}")

    print("✅ All systems online")
    yield
    print("🛑 KSP Platform shutting down ...")


# ══════════════════════════════════════════════════════════════════════════════
# FastAPI app
# ══════════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="KSP Intelligence Platform API",
    description="Layer C — LlamaIndex Intelligence Core with RouterQueryEngine + ReActAgent",
    version="2.0.0",
    lifespan=lifespan,
)

# Rate limiter state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:3001", "http://127.0.0.1:3001"],
    allow_origin_regex="https://.*\\.catalystserverless\\.com|https://.*\\.catalystappsail\\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Audit logging middleware ───────────────────────────────────────────────────
@app.middleware("http")
async def audit_middleware(request: Request, call_next):
    t0 = time.time()
    response = await call_next(request)
    elapsed_ms = int((time.time() - t0) * 1000)

    # Only log API endpoints
    path = str(request.url.path)
    if path.startswith("/api/"):
        # We skip POST /api/chat because we log it inside the chat route to capture the query and sources.
        if path == "/api/chat" and request.method == "POST":
            return response

        try:
            # Extract username from bearer token if present
            username = "anonymous"
            auth_header = request.headers.get("Authorization")
            if auth_header and auth_header.startswith("Bearer "):
                try:
                    from backend.auth_utils import verify_token
                    token = auth_header.split(" ")[1]
                    payload = verify_token(token)
                    if payload:
                        username = payload.get("username", "anonymous")
                except Exception:
                    pass

            conn = sqlite3.connect(str(DB_PATH))
            conn.execute("""
                INSERT INTO audit_log (timestamp, endpoint, method, client_ip, response_ms, status_code, username)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.utcnow().isoformat(),
                path,
                request.method,
                request.client.host if request.client else "unknown",
                elapsed_ms,
                response.status_code,
                username,
            ))
            conn.commit()
            conn.close()
        except Exception:
            pass  # Never let audit failure break the API

    return response


# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(analytics_router)
app.include_router(network_router)
app.include_router(profiling_router)
app.include_router(forecast_router)


# ── Root + Health ──────────────────────────────────────────────────────────────
@app.get("/")
async def root():
    return {
        "service": "KSP Intelligence Platform",
        "version": "2.0.0",
        "architecture": "LlamaIndex RouterQueryEngine + ReActAgent + Redis + Qdrant + Neo4j",
        "status": "operational",
    }


@app.get("/health")
async def health():
    import subprocess
    checks = {
        "database":  DB_PATH.exists(),
        "gemini_key": bool(os.getenv("GEMINI_API_KEY")),
    }

    # Redis check
    try:
        import redis
        r = redis.from_url("redis://localhost:6379/0", socket_timeout=1)
        r.ping()
        checks["redis"] = True
    except Exception:
        checks["redis"] = False

    # Qdrant check
    try:
        from qdrant_client import QdrantClient
        q = QdrantClient(host="localhost", port=6333, timeout=2)
        q.get_collections()
        checks["qdrant"] = True
    except Exception:
        checks["qdrant"] = False

    # Neo4j check
    try:
        from neo4j import GraphDatabase
        d = GraphDatabase.driver("bolt://localhost:7687",
                                  auth=("neo4j", "ksp_secret_2024"))
        d.verify_connectivity()
        checks["neo4j"] = True
        d.close()
    except Exception:
        checks["neo4j"] = False

    all_ok = all(v for k, v in checks.items() if k != "neo4j")  # neo4j optional
    return {
        "status": "healthy" if all_ok else "degraded",
        "checks": checks,
        "timestamp": datetime.utcnow().isoformat(),
    }



