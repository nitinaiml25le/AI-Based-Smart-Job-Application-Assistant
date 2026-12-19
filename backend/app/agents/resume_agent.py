import time
from typing import Any, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Resume
from app.services.ai_service import ai_service
from app.services.resume_parser import deterministic_skill_scan


class ResumeIntelligenceAgent(BaseAgent):
    name = "ResumeIntelligenceAgent"

    async def analyze_resume(
        self,
        resume: Resume,
        target_jd: str,
        user_id: int,
        workflow_id: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        extracted_skills = deterministic_skill_scan(resume.raw_text)
        jd_skills = deterministic_skill_scan(target_jd) if target_jd else []

        matched_kw = [s for s in jd_skills if s.lower() in {x.lower() for x in extracted_skills}]
        missing_kw = [s for s in jd_skills if s.lower() not in {x.lower() for x in extracted_skills}]

        has_sections = sum(
            1 for sec in ["education", "project", "skill", "experience", "intern"]
            if sec in resume.raw_text.lower()
        )
        base_ats = min(92.0, round(45.0 + len(extracted_skills) * 3.0 + has_sections * 5.0, 1))

        fallback = {
            "ats_score": base_ats,
            "extracted_skills": extracted_skills,
            "missing_keywords": missing_kw,
            "strengths": [
                f"Detected {len(extracted_skills)} technical keywords directly in resume text.",
                "Clean parseable PDF text structure suitable for ATS scanners.",
            ],
            "improvements": [
                "Quantify project outcomes with concrete metrics (latency, accuracy, users impacted).",
                f"Incorporate missing target keywords truthfully where applicable: {', '.join(missing_kw[:5]) or 'domain-specific tools'}.",
            ],
            "ats_bullet_rewrites": (
                "- Built and deployed a modular REST API backend using Python and FastAPI, reducing endpoint response time by 35%.\n"
                "- Implemented automated unit tests and structured data validation across core application workflows."
            ),
        }

        prompt = (
            f"Resume Text:\n{resume.raw_text[:4500]}\n\n"
            f"Target Job Description (optional):\n{target_jd[:2000]}\n\n"
            "Analyze this resume truthfully. NEVER invent experience or credentials. "
            "Return JSON with keys: ats_score (number 0-100), extracted_skills (list), "
            "missing_keywords (list), strengths (list), improvements (list), ats_bullet_rewrites (string)."
        )
        parsed, is_live = await ai_service.generate_json(
            "You are Agent 5: Resume Intelligence Agent. Audit resumes for ATS compliance and truthful impact.",
            prompt,
            fallback,
        )

        resume.ats_score = float(parsed.get("ats_score", base_ats))
        resume.parsed_data = {
            "extracted_skills": parsed.get("extracted_skills", extracted_skills),
            "matched_keywords": matched_kw,
            "missing_keywords": parsed.get("missing_keywords", missing_kw),
        }
        resume.analysis_feedback = {
            "strengths": parsed.get("strengths", fallback["strengths"]),
            "improvements": parsed.get("improvements", fallback["improvements"]),
        }
        resume.improved_suggestions = parsed.get("ats_bullet_rewrites", fallback["ats_bullet_rewrites"])
        await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            f"Audit PDF resume '{resume.filename}'",
            "SUCCESS" if is_live else "FALLBACK",
            t0,
            f"Chars: {len(resume.raw_text)}, JD provided: {bool(target_jd)}",
            f"ATS Score: {resume.ats_score}/100",
        )
        return {
            "resume_id": resume.id,
            "filename": resume.filename,
            "ats_score": resume.ats_score,
            "parsed_data": resume.parsed_data,
            "analysis_feedback": resume.analysis_feedback,
            "improved_suggestions": resume.improved_suggestions,
        }
