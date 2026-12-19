from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Skill, StudentProfile, User
from app.schemas import ProfileUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/profile", tags=["Profile"])


@router.get("")
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))).scalar_one_or_none()
    skills = (await db.execute(select(Skill).where(Skill.user_id == current_user.id))).scalars().all()
    return {
        "user": {"id": current_user.id, "full_name": current_user.full_name, "email": current_user.email},
        "profile": {
            "college": prof.college if prof else "",
            "degree": prof.degree if prof else "",
            "branch": prof.branch if prof else "",
            "semester": prof.semester if prof else "",
            "cgpa": prof.cgpa if prof else None,
            "programming_languages": prof.programming_languages if prof else [],
            "technical_skills": [s.name for s in skills],
            "soft_skills": prof.soft_skills if prof else [],
            "projects": prof.projects if prof else [],
            "certifications": prof.certifications if prof else [],
            "career_interests": prof.career_interests if prof else [],
            "preferred_locations": prof.preferred_locations if prof else [],
            "preferred_roles": prof.preferred_roles if prof else [],
            "experience_level": prof.experience_level if prof else "Fresher",
            "ai_career_summary": prof.ai_career_summary if prof else "",
        },
    }


@router.put("")
async def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))).scalar_one_or_none()
    if not prof:
        prof = StudentProfile(user_id=current_user.id)
        db.add(prof)

    prof.college = payload.college or ""
    prof.degree = payload.degree or ""
    prof.branch = payload.branch or ""
    prof.semester = payload.semester or ""
    prof.cgpa = payload.cgpa
    prof.programming_languages = payload.programming_languages
    prof.soft_skills = payload.soft_skills
    prof.projects = [p.model_dump() for p in payload.projects]
    prof.certifications = payload.certifications
    prof.career_interests = payload.career_interests
    prof.preferred_locations = payload.preferred_locations
    prof.preferred_roles = payload.preferred_roles
    prof.experience_level = payload.experience_level or "Fresher"

    await db.execute(delete(Skill).where(Skill.user_id == current_user.id))
    for sk in dict.fromkeys(payload.technical_skills):
        if sk.strip():
            db.add(Skill(user_id=current_user.id, name=sk.strip(), category="Technical"))

    await db.commit()
    return {"message": "Profile updated successfully."}
