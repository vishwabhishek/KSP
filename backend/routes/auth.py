"""
KSP — Authentication & Authorization Routes
"""

from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
import sqlite3
import uuid
from datetime import datetime
from backend.main import DB_PATH
from backend.auth_utils import hash_password, verify_password, generate_token, verify_token

router = APIRouter(prefix="/api/auth", tags=["Auth"])

class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str = "investigator"  # investigator, analyst, supervisor, admin, policymaker

class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/register")
async def register(req: RegisterRequest):
    if not req.username or not req.password:
        raise HTTPException(status_code=400, detail="Username and password are required")
    
    if req.role not in ("investigator", "analyst", "supervisor", "admin", "policymaker"):
        raise HTTPException(status_code=400, detail="Invalid role specified")

    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    # Check if username exists
    cursor.execute("SELECT username FROM users WHERE username = ?", (req.username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Hash password and insert
    pw_hash = hash_password(req.password)
    user_id = str(uuid.uuid4())
    created_at = datetime.utcnow().isoformat()
    
    try:
        cursor.execute("""
            INSERT INTO users (user_id, username, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, req.username, pw_hash, req.role, created_at))
        conn.commit()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    conn.close()
    
    token = generate_token(req.username, req.role)
    return {
        "status": "success",
        "message": "User registered successfully",
        "token": token,
        "username": req.username,
        "role": req.role
    }


@router.post("/login")
async def login(req: LoginRequest):
    if not req.username or not req.password:
        raise HTTPException(status_code=400, detail="Username and password are required")
        
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("SELECT password_hash, role FROM users WHERE username = ?", (req.username,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=401, detail="Invalid username or password")
        
    stored_hash, role = row
    if not verify_password(req.password, stored_hash):
        raise HTTPException(status_code=415, detail="Invalid username or password")
        
    token = generate_token(req.username, role)
    return {
        "status": "success",
        "token": token,
        "username": req.username,
        "role": role
    }


@router.get("/me")
async def get_me(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header missing or invalid")
        
    token = authorization.split(" ")[1]
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Token is expired or invalid")
        
    return {
        "username": payload.get("username"),
        "role": payload.get("role")
    }
