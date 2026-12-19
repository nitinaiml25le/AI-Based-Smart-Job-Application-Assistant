from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db
from app.routers import (
    agents,
    applications,
    assessment,
    auth,
    evidence,
    interview,
    jobs,
    market,
    opportunities,
    outcomes,
    profile,
    recruiter,
    resume,
    simulator,
    sprints,
    trust,
)
from app.security import api_rate_limiter


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="SmartHire AI 3.0 — The Autonomous Career Intelligence & Employability System. Know Your Potential. Prove Your Skills. Engineer Your Career.",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def sliding_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health":
        client_key = request.client.host if request.client else "local"
        if not api_rate_limiter.check(client_key):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please retry shortly."})
    return await call_next(request)


app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(resume.router)
app.include_router(interview.router)
app.include_router(applications.router)
app.include_router(agents.router)

# Next-gen career intelligence routers
app.include_router(evidence.router)
app.include_router(trust.router)
app.include_router(assessment.router)
app.include_router(simulator.router)
app.include_router(recruiter.router)
app.include_router(market.router)
app.include_router(sprints.router)

# v3.0 Career intelligence routers
app.include_router(opportunities.router)
app.include_router(outcomes.router)


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": "3.0.0",
        "ai_live": settings.is_ai_live,
        "jobs_live": settings.is_jobs_live,
    }
