"""
KSP — Pydantic schemas for request/response validation
"""

from pydantic import BaseModel
from typing import Optional, List, Any


class ChatRequest(BaseModel):
    query: str
    session_id: str = "default"
    language: str = "en"  # "en" or "kn"


class SourceCitation(BaseModel):
    fir_number: str
    crime_type: str
    location: str
    year: int
    relevance_score: float = 0.0


class ChatResponse(BaseModel):
    response: str
    sources: List[SourceCitation] = []
    session_id: str
    language: str = "en"
    original_query: str = ""
    translated_query: str = ""
    route_used: Optional[str] = None
    reasoning_steps: Optional[List[Any]] = None
    compliance_seal: Optional[Any] = None


class ExportPDFRequest(BaseModel):
    session_id: str
    title: str = "KSP Crime Intelligence — Conversation Export"
