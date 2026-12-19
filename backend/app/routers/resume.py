import os
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.config import settings
from app.database import get_db
from app.models import Resume, Skill, User
from app.security import get_current_user
from app.services.resume_parser import extract_text_from_pdf

router = APIRouter(prefix="/api/resume", tags=["Resume Intelligence"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload")
async def upload_and_analyze_resume(
    file: UploadFile = File(...),
    target_jd: str = Form(default=""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are supported.")

    contents = await file.read()
    if len(contents) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")

    if not contents.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF file header.")

    try:
        raw_text = extract_text_from_pdf(contents)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    safe_name = f"user_{current_user.id}_{uuid.uuid4().hex[:8]}.pdf"
    file_path = os.path.join(UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as f:
        f.write(contents)

    resume = Resume(
        user_id=current_user.id,
        filename=file.filename,
        file_path=file_path,
        raw_text=raw_text,
    )
    db.add(resume)
    await db.flush()

    result = await orchestrator.resume_agent.analyze_resume(
        resume=resume,
        target_jd=target_jd,
        user_id=current_user.id,
        workflow_id=f"resume-{uuid.uuid4().hex[:8]}",
        db=db,
    )

    existing_skills = {
        s.name.lower()
        for s in (await db.execute(select(Skill).where(Skill.user_id == current_user.id))).scalars().all()
    }
    for sk in result["parsed_data"].get("extracted_skills", []):
        if sk.lower() not in existing_skills:
            db.add(Skill(user_id=current_user.id, name=sk, verified_from_resume=True))
    await db.commit()

    return result


@router.get("/latest")
async def get_latest_resume(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resume = (
        await db.execute(select(Resume).where(Resume.user_id == current_user.id).order_by(Resume.created_at.desc()))
    ).scalars().first()
    if not resume:
        return {"resume": None}
    return {
        "resume": {
            "resume_id": resume.id,
            "filename": resume.filename,
            "ats_score": resume.ats_score,
            "parsed_data": resume.parsed_data,
            "analysis_feedback": resume.analysis_feedback,
            "improved_suggestions": resume.improved_suggestions,
            "created_at": resume.created_at.isoformat(),
        }
    }
