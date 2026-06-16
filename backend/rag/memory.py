"""
KSP Sentinel — Redis-backed Chat Memory Manager

Replaces the in-process dict with Redis so memory:
  1. Survives backend restarts
  2. Is shared across multiple uvicorn workers
  3. Auto-expires stale sessions (24h TTL)

Falls back silently to in-process dict if Redis is unavailable.
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Optional

# ── Redis connection ───────────────────────────────────────────────────────────
_redis_client = None
_fallback_store: Dict[str, List[Dict]] = {}   # used if Redis is down

REDIS_URL    = os.getenv("REDIS_URL", "redis://localhost:6379/0")
SESSION_TTL  = int(os.getenv("SESSION_TTL_SECONDS", "86400"))   # 24h
MAX_TURNS    = 8   # keep last 8 exchanges = 16 messages


def _get_redis():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        import redis as redis_lib
        r = redis_lib.from_url(REDIS_URL, decode_responses=True, socket_timeout=2)
        r.ping()
        _redis_client = r
        print(f"✅ Redis connected: {REDIS_URL}")
    except Exception as e:
        print(f"⚠️  Redis unavailable ({e}) — using in-memory fallback")
        _redis_client = None
    return _redis_client


def _session_key(session_id: str) -> str:
    return f"ksp:session:{session_id}"


# ── Public API ─────────────────────────────────────────────────────────────────

def add_turn(session_id: str, role: str, content: str) -> None:
    """Append one message to session history."""
    r = _get_redis()
    turn = {"role": role, "content": content[:4000], "timestamp": datetime.now().isoformat()}

    if r:
        try:
            key = _session_key(session_id)
            raw = r.get(key)
            history: List[Dict] = json.loads(raw) if raw else []
            history.append(turn)
            # keep last MAX_TURNS exchanges
            if len(history) > MAX_TURNS * 2:
                history = history[-(MAX_TURNS * 2):]
            r.set(key, json.dumps(history), ex=SESSION_TTL)
            return
        except Exception as e:
            print(f"⚠️  Redis write error: {e}")

    # Fallback
    if session_id not in _fallback_store:
        _fallback_store[session_id] = []
    _fallback_store[session_id].append(turn)
    if len(_fallback_store[session_id]) > MAX_TURNS * 2:
        _fallback_store[session_id] = _fallback_store[session_id][-(MAX_TURNS * 2):]


def get_history(session_id: str) -> List[Dict]:
    """Return full conversation history for a session."""
    r = _get_redis()
    if r:
        try:
            raw = r.get(_session_key(session_id))
            return json.loads(raw) if raw else []
        except Exception:
            pass
    return _fallback_store.get(session_id, [])


def get_history_block(session_id: str) -> str:
    """Return a formatted string block for prompt injection."""
    msgs = get_history(session_id)
    if not msgs:
        return ""
    lines = []
    for m in msgs[-10:]:
        role = "Investigator" if m["role"] == "user" else "KSP-AI"
        lines.append(f"{role}: {m['content'][:400]}")
    return "CONVERSATION HISTORY:\n" + "\n".join(lines)


def clear_session(session_id: str) -> None:
    """Delete a session's memory."""
    r = _get_redis()
    if r:
        try:
            r.delete(_session_key(session_id))
            return
        except Exception:
            pass
    _fallback_store.pop(session_id, None)


def get_all_sessions() -> List[str]:
    """List all active session IDs (Redis only)."""
    r = _get_redis()
    if r:
        try:
            keys = r.keys("ksp:session:*")
            return [k.replace("ksp:session:", "") for k in keys]
        except Exception:
            pass
    return list(_fallback_store.keys())
