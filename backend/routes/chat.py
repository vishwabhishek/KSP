"""
KSP — Chat Routes
Handles conversational AI queries with memory and source citations
"""

import os
import io
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse

import time
import sqlite3
from backend.models.schemas import ChatRequest, ChatResponse, ExportPDFRequest
from backend.rag.engine import chat, get_history, clear_session
from backend.auth_utils import get_current_user, RoleChecker
from backend.main import DB_PATH

allowed_roles = RoleChecker(["investigator", "analyst", "supervisor", "admin"])

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest, request: Request, user: dict = Depends(allowed_roles)):
    """Main conversational AI endpoint with auth and detailed audit logging"""
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    t0 = time.time()
    result = await chat(
        query=req.query,
        session_id=req.session_id,
        language=req.language
    )
    elapsed_ms = int((time.time() - t0) * 1000)

    # Detailed audit logging (captures user_id/username, query, and returned source citations)
    try:
        conn = sqlite3.connect(str(DB_PATH))
        sources_list = []
        for s in result.get("sources", []):
            if isinstance(s, dict):
                sources_list.append({
                    "fir_number": s.get("fir_number", ""),
                    "crime_type": s.get("crime_type", ""),
                    "location": s.get("location", ""),
                    "year": s.get("year", 0),
                    "relevance_score": s.get("relevance_score", 0.0)
                })
            else:
                sources_list.append({
                    "fir_number": getattr(s, "fir_number", ""),
                    "crime_type": getattr(s, "crime_type", ""),
                    "location": getattr(s, "location", ""),
                    "year": getattr(s, "year", 0),
                    "relevance_score": getattr(s, "relevance_score", 0.0)
                })
        conn.execute("""
            INSERT INTO audit_log (timestamp, endpoint, method, client_ip, response_ms, status_code, username, query, sources)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.utcnow().isoformat(),
            "/api/chat",
            "POST",
            request.client.host if request.client else "unknown",
            elapsed_ms,
            200,
            user.get("username", "anonymous"),
            req.query,
            json.dumps(sources_list)
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"⚠️ Chat audit log failure: {e}")

    return ChatResponse(
        response=result["response"],
        sources=result["sources"],
        session_id=req.session_id,
        language=req.language,
        original_query=result["original_query"],
        translated_query=result["translated_query"],
        route_used=result.get("route_used"),
        reasoning_steps=result.get("reasoning_steps"),
        compliance_seal=result.get("compliance_seal")
    )


@router.get("/tts")
async def text_to_speech(text: str, language: str = "en", user: dict = Depends(allowed_roles)):
    """Convert response text to speech using gTTS and stream the audio back"""
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
        
    try:
        from gtts import gTTS
        lang_code = "kn" if language.lower() == "kn" else "en"
        tts = gTTS(text=text, lang=lang_code, slow=False)
        
        mp3_fp = io.BytesIO()
        tts.write_to_fp(mp3_fp)
        mp3_fp.seek(0)
        
        return StreamingResponse(mp3_fp, media_type="audio/mpeg")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")


@router.get("/history/{session_id}")
async def get_history_endpoint(session_id: str, user: dict = Depends(allowed_roles)):
    """Get conversation history for a session"""
    history = get_history(session_id)
    return {"session_id": session_id, "history": history, "turn_count": len(history) // 2}


@router.delete("/history/{session_id}")
async def clear_history(session_id: str, user: dict = Depends(allowed_roles)):
    """Clear conversation history for a session"""
    clear_session(session_id)
    return {"message": f"Session {session_id} cleared"}



@router.post("/export-pdf")
async def export_pdf(req: ExportPDFRequest, user: dict = Depends(allowed_roles)):
    """Export conversation history as PDF"""
    history = get_history(req.session_id)
    if not history:
        raise HTTPException(status_code=404, detail="No conversation history found")

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.colors import HexColor, black, white
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
        from reportlab.lib.units import cm

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )

        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=6,
            textColor=HexColor('#1e40af'),
        )
        story.append(Paragraph("🔵 KSP Crime Intelligence Platform", title_style))
        story.append(Paragraph(req.title, styles['Heading2']))
        story.append(Paragraph(
            f"Session ID: {req.session_id} | Exported: {datetime.now().strftime('%d %B %Y %H:%M')}",
            styles['Normal']
        ))
        story.append(HRFlowable(width="100%", thickness=1, color=HexColor('#1e40af')))
        story.append(Spacer(1, 0.5*cm))

        user_style = ParagraphStyle('User', parent=styles['Normal'],
            fontSize=11, textColor=HexColor('#1d4ed8'), spaceAfter=4, spaceBefore=8)
        ai_style = ParagraphStyle('AI', parent=styles['Normal'],
            fontSize=10, textColor=black, spaceAfter=4, leftIndent=20)

        for turn in history:
            role = turn.get("role", "")
            content = turn.get("content", "").replace("\n", "<br/>")
            ts = turn.get("timestamp", "")[:19]

            if role == "user":
                story.append(Paragraph(f"<b>🔍 Investigator [{ts}]:</b>", user_style))
                story.append(Paragraph(content, ai_style))
            elif role == "assistant":
                story.append(Paragraph(f"<b>🤖 KSP-AI:</b>", user_style))
                story.append(Paragraph(content, ai_style))
            story.append(Spacer(1, 0.2*cm))

        doc.build(story)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="ksp_conversation_{req.session_id}.pdf"'}
        )

    except ImportError:
        raise HTTPException(status_code=500, detail="ReportLab not installed. Run: pip install reportlab")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")
