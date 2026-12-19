"""Skill Evidence Intelligence Graph router."""
import os
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.config import settings
from app.database import get_db
from app.models import SkillEvidence, User
from app.schemas import ChallengeGenerateRequest, ChallengeSubmitRequest, EvidenceLinkRequest
from app.security import get_current_user
from app.services.resume_parser import extract_text_from_pdf

router = APIRouter(prefix="/api/evidence", tags=["Skill Evidence Graph"])

DOC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads", "project_docs")
os.makedirs(DOC_DIR, exist_ok=True)


@router.get("/graph")
async def get_skill_evidence_graph(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.skill_evidence_agent.sync_and_build_graph(
        user_id=current_user.id,
        workflow_id=f"ev-{uuid.uuid4().hex[:8]}",
        db=db,
    )


@router.post("/github")
async def add_github_evidence(
    payload: EvidenceLinkRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.skill_evidence_agent.attach_github_evidence(
            user_id=current_user.id,
            skill_name=payload.skill_name,
            github_url=payload.github_url,
            note=payload.note,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/upload-doc")
async def upload_project_documentation(
    skill_name: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing file name.")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".pdf", ".md", ".txt"}:
        raise HTTPException(status_code=400, detail="Only .pdf, .md, or .txt project documentation files are supported.")

    contents = await file.read()
    if len(contents) == 0 or len(contents) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File must be between 1 byte and {settings.MAX_UPLOAD_MB} MB.")

    if ext == ".pdf":
        if not contents.startswith(b"%PDF"):
            raise HTTPException(status_code=400, detail="Invalid PDF file header.")
        try:
            text_preview = extract_text_from_pdf(contents)[:600]
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    else:
        text_preview = contents.decode("utf-8", errors="ignore").strip()[:600]
        if len(text_preview) < 10:
            raise HTTPException(status_code=400, detail="Documentation file has insufficient text content.")

    safe_name = f"doc_u{current_user.id}_{uuid.uuid4().hex[:8]}{ext}"
    path = os.path.join(DOC_DIR, safe_name)
    with open(path, "wb") as f:
        f.write(contents)

    row = (
        await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == current_user.id, SkillEvidence.skill_name.ilike(skill_name.strip())))
    ).scalar_one_or_none()
    if not row:
        row = SkillEvidence(user_id=current_user.id, skill_name=skill_name.strip())
        db.add(row)

    docs = list(row.uploaded_docs or [])
    docs.append({"filename": file.filename, "path": path, "summary": text_preview[:180]})
    row.uploaded_docs = docs
    await db.commit()

    return await orchestrator.skill_evidence_agent.sync_and_build_graph(
        user_id=current_user.id,
        workflow_id=f"ev-doc-{uuid.uuid4().hex[:8]}",
        db=db,
    )


@router.post("/challenge")
async def generate_challenge(
    payload: ChallengeGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.skill_evidence_agent.generate_practical_challenge(
        user_id=current_user.id,
        skill_name=payload.skill_name,
        db=db,
    )


@router.post("/challenge/submit")
async def submit_challenge(
    payload: ChallengeSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.skill_evidence_agent.evaluate_challenge(
        user_id=current_user.id,
        skill_name=payload.skill_name,
        submission_text=payload.submission_text,
        db=db,
    )
