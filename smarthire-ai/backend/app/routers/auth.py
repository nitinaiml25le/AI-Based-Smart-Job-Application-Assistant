from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Skill, StudentProfile, User
from app.schemas import TokenResponse, UserLogin, UserRegister
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email is already registered.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()

    profile = StudentProfile(
        user_id=user.id,
        degree="B.Tech / B.E.",
        branch="Computer Science & Engineering",
        semester="7th Semester",
        programming_languages=["Python", "SQL", "JavaScript"],
        soft_skills=["Problem Solving", "Communication", "Team Collaboration"],
        career_interests=["Artificial Intelligence", "Full-Stack Development"],
        preferred_locations=["Bengaluru", "Remote"],
        preferred_roles=["AI / Machine Learning Intern", "Full-Stack Software Engineer"],
        experience_level="Fresher",
    )
    db.add(profile)
    for sk in ["Python", "SQL", "Git", "REST APIs"]:
        db.add(Skill(user_id=user.id, name=sk, category="Technical"))

    await db.commit()
    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
    }


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
    }


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "email": current_user.email, "full_name": current_user.full_name}
