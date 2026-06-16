import hmac
import hashlib
import time
import json
import base64
import os

SECRET_KEY = os.getenv("JWT_SECRET")
if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET environment variable is required")

def hash_password(password: str) -> str:
    """Hash password using PBKDF2 with SHA256"""
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return f"{base64.b64encode(salt).decode('utf-8')}:{base64.b64encode(key).decode('utf-8')}"

def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hashed value"""
    try:
        salt_b64, key_b64 = hashed.split(":")
        salt = base64.b64decode(salt_b64)
        key = base64.b64decode(key_b64)
        new_key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
        return hmac.compare_digest(key, new_key)
    except Exception:
        return False

def generate_token(username: str, role: str) -> str:
    """Generate custom secure JWT-like token"""
    payload = {
        "username": username,
        "role": role,
        "exp": time.time() + 86400 * 7  # 7 days
    }
    payload_json = json.dumps(payload).encode('utf-8')
    payload_b64 = base64.urlsafe_b64encode(payload_json).decode('utf-8').rstrip("=")
    
    sig = hmac.new(SECRET_KEY.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode('utf-8').rstrip("=")
    
    return f"{payload_b64}.{sig_b64}"

def verify_token(token: str) -> dict:
    """Verify custom token and return payload if valid"""
    try:
        payload_b64, sig_b64 = token.split(".")
        expected_sig = hmac.new(SECRET_KEY.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).digest()
        expected_sig_b64 = base64.urlsafe_b64encode(expected_sig).decode('utf-8').rstrip("=")
        
        if not hmac.compare_digest(sig_b64.encode('utf-8'), expected_sig_b64.encode('utf-8')):
            return None
            
        padding = "=" * (4 - len(payload_b64) % 4)
        payload_json = base64.urlsafe_b64decode(payload_b64 + padding)
        payload = json.loads(payload_json)
        
        if payload.get("exp", 0) < time.time():
            return None
            
        return payload
    except Exception:
        return None


# FastAPI dependencies for Authentication and RBAC
from fastapi import Header, HTTPException, Depends

def get_current_user(authorization: str = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header"
        )
    token = authorization.split(" ")[1]
    payload = verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Token is expired or invalid"
        )
    return payload


class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in self.allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Not enough permissions to access this resource"
            )
        return user

