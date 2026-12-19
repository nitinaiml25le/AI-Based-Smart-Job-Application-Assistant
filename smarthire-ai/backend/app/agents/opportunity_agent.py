"""Expanded Opportunity Discovery Agent covering 8 transparent career opportunity categories."""
import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import Opportunity, Skill, SkillEvidence, StudentProfile


CURATED_OPPORTUNITIES: List[Dict[str, Any]] = [
    {
        "external_id": "curated-intern-aiml-01",
        "category": "Internship",
        "title": "Applied AI / ML Engineering Summer Intern (Student Track)",
        "organization": "Hugging Face Open Ecosystem (Curated Reference)",
        "location": "Remote / Global",
        "eligibility": "B.Tech / B.E. / M.Sc. Students (2nd-4th Year) with Python & ML fundamentals",
        "deadline": "Rolling Cohort",
        "required_skills": ["Python", "Machine Learning", "PyTorch", "Git"],
        "quality_indicators": ["Transparent Public Org", "GitHub Portfolio Recommended", "Educational Reference"],
        "description": "Curated internship benchmark representing open-source/applied ML engineering student tracks. Requires documented Python + ML repositories.",
        "source_url": "https://huggingface.co/jobs",
        "source_provider": "SmartHire Transparent Curated Catalog",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-grad-swe-02",
        "category": "Graduate Trainee",
        "title": "Software Engineer Graduate Trainee (Fresher Backend/Cloud)",
        "organization": "Cloud Native Entry Cohort (Curated Reference)",
        "location": "Bengaluru / Hybrid",
        "eligibility": "2025/2026 Graduates, B.Tech/MCA, 0-1 yrs experience",
        "deadline": "2027-01-31",
        "required_skills": ["Python", "SQL", "REST API", "Docker", "Git"],
        "quality_indicators": ["Structured Onboarding", "Fresher Eligible", "Transparent Track"],
        "description": "Entry-level graduate engineering program focusing on API reliability, relational databases, and containerized deployment.",
        "source_url": "https://careers.cncf.io",
        "source_provider": "SmartHire Transparent Curated Catalog",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-hack-genai-03",
        "category": "Hackathon",
        "title": "Global Applied AI & Developer Tools Hackathon",
        "organization": "Devpost / MLH Open Hackathons",
        "location": "Online / Worldwide",
        "eligibility": "Open to College Students & Solo/Team Builders",
        "deadline": "Quarterly Tracks",
        "required_skills": ["Python", "React", "FastAPI", "TypeScript"],
        "quality_indicators": ["Verified Hackathon Platform", "Portfolio Artifact Builder", "No Fee"],
        "description": "Build working prototypes with public GitHub repos to convert claimed skills into documented project evidence.",
        "source_url": "https://devpost.com/hackathons",
        "source_provider": "Devpost Directory (Curated Reference)",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-res-srp-04",
        "category": "Research",
        "title": "Undergraduate AI & Systems Research Fellowship Directory",
        "organization": "Academic & Open Research Labs",
        "location": "Hybrid / University Labs",
        "eligibility": "Pre-final / Final Year Undergraduates with strong GPA & project reports",
        "deadline": "Seasonal Intake",
        "required_skills": ["Python", "Machine Learning", "Statistics", "PyTorch"],
        "quality_indicators": ["Academic Mentorship", "Publication Track", "Stipend/Credit varies"],
        "description": "Structured research mentorship focusing on reproducible experiments, evaluation harnesses, and technical writing.",
        "source_url": "https://allenai.org/careers",
        "source_provider": "SmartHire Curated Research Index",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-oss-gsoc-05",
        "category": "Open Source",
        "title": "Google Summer of Code & Open Source Contributor Programs",
        "organization": "Google Open Source / Mentoring Orgs",
        "location": "Remote",
        "eligibility": "Students & New Open-Source Contributors (18+)",
        "deadline": "Annual Spring Window",
        "required_skills": ["Git", "Python", "JavaScript", "Docker"],
        "quality_indicators": ["High Employer Signal", "Public PR History", "Global Stipend"],
        "description": "Contribute verified pull requests to established open-source repositories under experienced maintainer mentorship.",
        "source_url": "https://summerofcode.withgoogle.com",
        "source_provider": "Google Open Source (Official Portal)",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-comp-icpc-06",
        "category": "Competition",
        "title": "Kaggle & Algorithmic Coding Challenges (Kaggle / Codeforces)",
        "organization": "Kaggle / ICPC Community",
        "location": "Online",
        "eligibility": "Open to All Students",
        "deadline": "Continuous Challenges",
        "required_skills": ["Data Structures", "Python", "Machine Learning", "Pandas"],
        "quality_indicators": ["Public Leaderboard Signal", "Objective Ranking", "Free Entry"],
        "description": "Benchmark algorithmic problem solving and tabular/NLP modeling performance against reproducible test datasets.",
        "source_url": "https://www.kaggle.com/competitions",
        "source_provider": "Kaggle Official Directory",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-schol-tech-07",
        "category": "Scholarship",
        "title": "Generation Google & Linux Foundation Training Scholarships",
        "organization": "Google / Linux Foundation LiFT",
        "location": "Global / Regional",
        "eligibility": "Undergraduate & Graduate CS/Engineering Students",
        "deadline": "Annual Application Cycle",
        "required_skills": ["Python", "Linux", "Cloud", "Git"],
        "quality_indicators": ["Merit/Impact Reviewed", "Official Foundation Program", "Zero Application Cost"],
        "description": "Tuition and cloud-certification scholarships supporting students demonstrating technical leadership and community impact.",
        "source_url": "https://buildyourfuture.withgoogle.com/scholarships",
        "source_provider": "Google Build Your Future",
        "last_verified_at": "2026-12-13",
    },
    {
        "external_id": "curated-train-cert-08",
        "category": "Training",
        "title": "FastAPI, Cloud & Deep Learning Specialization Tracks",
        "organization": "DeepLearning.AI / FastAPI / Microsoft Learn",
        "location": "Online Self-Paced",
        "eligibility": "Open to All Learners",
        "deadline": "Always Open",
        "required_skills": ["Python", "FastAPI", "SQL", "Machine Learning"],
        "quality_indicators": ["Hands-on Labs", "Structured Curriculum", "Free Audit / Docs"],
        "description": "Practical engineering training tracks pairing interactive labs with real implementation projects.",
        "source_url": "https://learn.microsoft.com/en-us/training/",
        "source_provider": "Official Vendor Training Portals",
        "last_verified_at": "2026-12-13",
    },
]


class OpportunityDiscoveryAgent(BaseAgent):
    name = "OpportunityDiscoveryAgent"

    async def ensure_catalog_seeded(self, db: AsyncSession) -> None:
        existing_ids = set(
            (await db.execute(select(Opportunity.external_id))).scalars().all()
        )
        added = False
        for item in CURATED_OPPORTUNITIES:
            if item["external_id"] not in existing_ids:
                db.add(Opportunity(**item, is_curated=True))
                added = True
        if added:
            await db.commit()

    async def discover(
        self,
        user_id: int,
        category: str,
        query: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        await self.ensure_catalog_seeded(db)

        stmt = select(Opportunity)
        if category and category.lower() != "all":
            stmt = stmt.where(Opportunity.category.ilike(category.strip()))
        rows = (await db.execute(stmt)).scalars().all()

        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        skills = [s.name.lower() for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()]
        langs = [s.lower() for s in (prof.programming_languages or [])] if prof else []
        student_skills = set(skills + langs)
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        verified_set = {e.skill_name.lower() for e in evidences if e.verification_status in ("tested", "verified")}

        q_low = (query or "").strip().lower()
        results: List[Dict[str, Any]] = []
        for opp in rows:
            hay = f"{opp.title} {opp.organization} {opp.category} {' '.join(opp.required_skills or [])} {opp.description}".lower()
            if q_low and q_low not in hay:
                continue

            reqs = [str(r) for r in (opp.required_skills or [])]
            matched = [r for r in reqs if r.lower() in student_skills]
            verified_hits = [r for r in reqs if r.lower() in verified_set]
            relevance = round(((len(matched) * 0.7 + len(verified_hits) * 0.3) / max(1, len(reqs))) * 100.0, 1)
            relevance = min(100.0, relevance)

            deg = (prof.degree or "") if prof else ""
            eligibility_fit = (
                f"Likely eligible ({deg or 'Student profile'} matches student/fresher scope)"
                if "student" in opp.eligibility.lower() or "fresher" in opp.eligibility.lower() or "undergrad" in opp.eligibility.lower() or "all" in opp.eligibility.lower()
                else f"Check cohort rules: {opp.eligibility}"
            )

            results.append({
                "id": opp.id,
                "category": opp.category,
                "title": opp.title,
                "organization": opp.organization,
                "location": opp.location,
                "eligibility": opp.eligibility,
                "eligibility_analysis": eligibility_fit,
                "deadline": opp.deadline,
                "required_skills": reqs,
                "matched_skills": matched,
                "missing_skills": [r for r in reqs if r.lower() not in student_skills],
                "skill_relevance": relevance,
                "quality_indicators": opp.quality_indicators,
                "description": opp.description,
                "source_url": opp.source_url,
                "source_provider": opp.source_provider,
                "last_verified_at": opp.last_verified_at,
                "is_curated": opp.is_curated,
            })

        results.sort(key=lambda x: x["skill_relevance"], reverse=True)
        await self.log_execution(
            db, user_id, f"opp-{int(t0)}",
            f"Discover opportunities (category={category or 'All'})",
            "SUCCESS", t0, f"Query: {query or '-'}", f"Returned {len(results)} opportunities",
        )
        return {
            "opportunities": results,
            "categories": ["Internship", "Graduate Trainee", "Hackathon", "Research", "Open Source", "Competition", "Scholarship", "Training"],
            "source_disclosure": (
                "Opportunities combine verified public program portals with SmartHire's transparent curated reference catalog "
                "(last verified 2026-12-13). Always inspect deadlines and cohort rules at the official source URL before applying."
            ),
        }
