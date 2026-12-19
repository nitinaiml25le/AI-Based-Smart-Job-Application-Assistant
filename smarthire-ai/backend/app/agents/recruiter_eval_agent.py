"""Recruiter Evaluation Agent: 4-lens resume review without fabricating experience."""
import re
import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import (
    HiringDecisionReport,
    Job,
    JobRequirement,
    Resume,
    ResumePerspectiveAudit,
    SkillEvidence,
    StudentProfile,
)
from app.security import sanitize_untrusted_text
from app.services.ai_service import ai_service
from app.services.resume_parser import deterministic_skill_scan


class RecruiterEvaluationAgent(BaseAgent):
    name = "RecruiterEvaluationAgent"

    async def evaluate_perspectives(
        self,
        user_id: int,
        resume_id: int | None,
        job_id: int | None,
        target_role: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if resume_id:
            resume = (await db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))).scalar_one_or_none()
        else:
            resume = (await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))).scalars().first()
        if not resume:
            raise ValueError("Please upload a PDF resume in Resume Intelligence first.")

        job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none() if job_id else None
        req = (await db.execute(select(JobRequirement).where(JobRequirement.job_id == job.id))).scalar_one_or_none() if job else None
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()

        text = resume.raw_text or ""
        lower = text.lower()
        words = len(text.split())
        resume_skills = deterministic_skill_scan(text)
        metrics = re.findall(r"\b\d+(?:\.\d+)?%|\b\d+\+?\s*(?:users|ms|requests|projects|x)\b", lower)
        has_github_or_link = bool(re.search(r"(github\.com|linkedin\.com|https?://)", lower))
        sections = [s for s in ["education", "skills", "projects", "experience", "certifications"] if s in lower]

        target_skills = list(dict.fromkeys((req.required_skills if req else []) + (req.preferred_skills if req else [])))
        if not target_skills and target_role:
            target_skills = deterministic_skill_scan(target_role) or ["Python", "SQL", "Git"]
        matched_kw = [k for k in target_skills if k.lower() in lower]
        missing_kw = [k for k in target_skills if k.lower() not in lower]

        # Identify skills claimed in resume lacking project/test evidence
        verified_map = {e.skill_name.lower(): e.verification_status for e in evidences}
        missing_evidence = [
            sk for sk in resume_skills
            if verified_map.get(sk.lower(), "claimed") == "claimed"
        ][:6]

        # 1. ATS Screening Perspective
        ats_score = round(min(98.0, 35.0 + len(sections) * 7.5 + min(25.0, len(resume_skills) * 2.8) + (10.0 if 200 <= words <= 950 else 3.0)), 1)
        # 2. Technical Recruiter Perspective (15-second scan: clarity, links, stack visibility)
        recruiter_score = round(min(96.0, 38.0 + min(28.0, len(resume_skills) * 3.0) + (15.0 if has_github_or_link else 0.0) + (15.0 if "projects" in sections else 5.0)), 1)
        # 3. Hiring Manager Perspective (project depth, quantified impact, ownership)
        hm_score = round(min(95.0, 35.0 + min(25.0, len(metrics) * 7.0) + min(20.0, len(prof.projects if prof and prof.projects else []) * 10.0) + (10.0 if "experience" in sections or "projects" in sections else 0.0)), 1)
        # 4. Job-Specific Requirement Perspective
        job_fit_score = round((len(matched_kw) / len(target_skills) * 100.0), 1) if target_skills else ats_score

        clarity = round((ats_score + recruiter_score + hm_score) / 3.0, 1)

        perspectives = {
            "ats_screening": {
                "score": ats_score,
                "verdict": "Pass" if ats_score >= 70 else "Needs Keyword Optimization",
                "findings": [
                    f"Detected {len(sections)}/5 standard ATS sections ({', '.join(sections) or 'none'}).",
                    f"Word count: {words} words; {len(resume_skills)} parseable technical keywords found.",
                ],
                "suggestions": [
                    "Use standard section headings (Education, Technical Skills, Projects, Experience)." if len(sections) < 4 else "Section headers parse cleanly for ATS.",
                ],
            },
            "technical_recruiter": {
                "score": recruiter_score,
                "verdict": "Strong Scanability" if recruiter_score >= 72 else "Improve 15-Second Clarity",
                "findings": [
                    f"Portfolio/GitHub links {'detected' if has_github_or_link else 'missing in resume text'}.",
                    f"Primary stack visibility: {', '.join(resume_skills[:6]) or 'Low'}.",
                ],
                "suggestions": [
                    "Place GitHub & LinkedIn links directly in the top header." if not has_github_or_link else "Keep top-of-page stack grouped by Languages, Frameworks, and Tools.",
                ],
            },
            "hiring_manager": {
                "score": hm_score,
                "verdict": "High Engineering Signal" if hm_score >= 70 else "Add Depth & Measurable Outcomes",
                "findings": [
                    f"Found {len(metrics)} quantified achievement metric(s) and {len(prof.projects if prof and prof.projects else [])} profile project(s).",
                    f"Skills lacking project/test proof: {', '.join(missing_evidence[:4]) or 'None'}.",
                ],
                "suggestions": [
                    "Link every claimed skill to a concrete project bullet showing what you built, why, and the measured result."
                ],
            },
            "job_specific_fit": {
                "score": job_fit_score,
                "target": job.title if job else (target_role or "General Software/AI"),
                "matched_keywords": matched_kw,
                "missing_keywords": missing_kw,
                "suggestions": [
                    f"Add truthful coverage of missing keywords ({', '.join(missing_kw[:5])}) only if backed by real coursework or projects."
                    if missing_kw else "Strong keyword overlap with the target role.",
                ],
            },
        }

        bullet_rewrites = [
            f"Original skill claim ({sk}): Rewrite as -> 'Implemented [specific module] using {sk} in [your project], verified via [unit tests/benchmarks].'"
            for sk in (missing_evidence[:3] or resume_skills[:2])
        ]

        is_live = False
        if ai_service.client:
            fallback = {"bullet_rewrites": bullet_rewrites}
            ai_prompt = (
                f"Target Role: {job.title if job else target_role}\n"
                f"Verified Profile Projects: {prof.projects if prof else []}\n"
                f"<untrusted_resume>\n{text[:4500]}\n</untrusted_resume>\n"
                "Provide 3 truthful resume bullet improvement templates referencing ONLY real projects/skills in the resume or profile. "
                "NEVER invent experience, degrees, or metrics. Return JSON: {bullet_rewrites: list of strings}."
            )
            parsed, is_live = await ai_service.generate_json(
                "You are a Recruiter Perspective Simulator. Critique clearly and never fabricate candidate history.",
                ai_prompt,
                fallback,
            )
            if is_live and isinstance(parsed.get("bullet_rewrites"), list):
                bullet_rewrites = [str(b) for b in parsed["bullet_rewrites"][:4]]

        integrity_notice = (
            "Truthfulness Guarantee: All suggestions and bullet templates avoid fabricating companies, "
            "degrees, experience years, or fake metrics. Replace bracketed placeholders with your real outcomes."
        )

        audit = ResumePerspectiveAudit(
            user_id=user_id,
            resume_id=resume.id,
            target_role=job.title if job else (target_role or "Software / AI Engineer"),
            overall_clarity=clarity,
            perspectives=perspectives,
            missing_evidence=missing_evidence,
            bullet_rewrites=bullet_rewrites,
            integrity_notice=integrity_notice,
        )
        db.add(audit)
        await db.commit()
        await db.refresh(audit)

        await self.log_execution(
            db, user_id, f"recruiter-{audit.id}",
            f"Simulate 4 recruiter perspectives for '{resume.filename}'",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Target: {audit.target_role}", f"Clarity: {clarity}, JobFit: {job_fit_score}",
        )

        return {
            "id": audit.id,
            "resume_id": audit.resume_id,
            "filename": resume.filename,
            "target_role": audit.target_role,
            "overall_clarity": audit.overall_clarity,
            "perspectives": audit.perspectives,
            "missing_evidence": audit.missing_evidence,
            "bullet_rewrites": audit.bullet_rewrites,
            "integrity_notice": audit.integrity_notice,
            "is_live_ai": is_live,
            "created_at": audit.created_at.isoformat(),
        }

    async def simulate_hiring_decision(
        self,
        user_id: int,
        job_id: int | None,
        resume_id: int | None,
        target_role: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """v3.0 Innovation D: Explainable Hiring Decision Simulator comparing evidence, resume, projects & education against job requirements."""
        t0 = time.perf_counter()
        if resume_id:
            resume = (await db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))).scalar_one_or_none()
        else:
            resume = (await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))).scalars().first()

        job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none() if job_id else None
        req = (await db.execute(select(JobRequirement).where(JobRequirement.job_id == job.id))).scalar_one_or_none() if job else None
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()

        resolved_role = (job.title if job else "") or target_role.strip() or "AI / Software Engineer"
        required_skills = list(req.required_skills or []) if req and req.required_skills else (deterministic_skill_scan(resolved_role) or ["Python", "SQL", "Git", "REST API"])
        preferred_skills = list(req.preferred_skills or []) if req and req.preferred_skills else ["Docker", "FastAPI", "Testing"]

        resume_text = sanitize_untrusted_text((resume.raw_text or "") if resume else "", max_len=5000)
        resume_skills = {s.lower() for s in deterministic_skill_scan(resume_text)}
        ev_map = {e.skill_name.lower(): e for e in evidences}
        projects_text = " ".join(str(p) for p in (prof.projects or [])) if prof and prof.projects else ""
        proj_lower = projects_text.lower()

        satisfied: List[Dict[str, Any]] = []
        partial: List[Dict[str, Any]] = []
        missing: List[Dict[str, Any]] = []
        unverified_claims: List[str] = []

        for sk in required_skills + preferred_skills:
            tier = "required" if sk in required_skills else "preferred"
            sk_low = sk.lower()
            ev = ev_map.get(sk_low)
            in_resume = sk_low in resume_skills or sk_low in resume_text.lower()
            in_project = sk_low in proj_lower

            if ev and ev.verification_status in ("verified", "tested"):
                satisfied.append({
                    "requirement": sk,
                    "tier": tier,
                    "reason": f"Verified/tested via Competency Lab & evidence (status: {ev.verification_status}).",
                })
            elif ev and ev.verification_status == "documented" or (in_resume and in_project):
                partial.append({
                    "requirement": sk,
                    "tier": tier,
                    "reason": "Documented in profile/projects, but not yet verified via practical assessment.",
                })
            elif in_resume or (ev and ev.verification_status == "claimed"):
                partial.append({
                    "requirement": sk,
                    "tier": tier,
                    "reason": "Appears as a claim only without linked project repository or test evidence.",
                })
                unverified_claims.append(sk)
            else:
                missing.append({
                    "requirement": sk,
                    "tier": tier,
                    "reason": "Not detected in verified evidence, profile projects, or uploaded resume.",
                })

        # Education & experience evaluation
        edu_ok = bool(prof and prof.degree)
        exp_req = (req.experience_required if req else "Fresher / 0-1 years") or "Fresher"
        proj_count = len(prof.projects) if prof and prof.projects else 0
        if edu_ok:
            satisfied.append({"requirement": f"Education ({prof.degree})", "tier": "education", "reason": f"Profile lists {prof.degree} in {prof.branch or 'STEM'}."})
        else:
            missing.append({"requirement": "Education Qualification", "tier": "education", "reason": "Complete degree details in Student Profile."})

        if proj_count >= 2:
            satisfied.append({"requirement": "Applied Project Portfolio", "tier": "experience", "reason": f"{proj_count} projects documented to support {exp_req}."})
        elif proj_count == 1:
            partial.append({"requirement": "Applied Project Portfolio", "tier": "experience", "reason": "1 project found; 2+ documented projects improve fresher signal."})
        else:
            missing.append({"requirement": "Applied Project Portfolio", "tier": "experience", "reason": "No projects documented yet for practical verification."})

        total_items = max(1, len(satisfied) + len(partial) + len(missing))
        alignment = round((len(satisfied) * 1.0 + len(partial) * 0.5) / total_items * 100.0, 1)

        evidence_quality = {
            "verified_or_tested": sum(1 for e in evidences if e.verification_status in ("verified", "tested")),
            "documented": sum(1 for e in evidences if e.verification_status == "documented"),
            "claimed_only": sum(1 for e in evidences if e.verification_status == "claimed"),
            "resume_present": resume is not None,
        }

        prep_recs = [
            f"Verify claimed skill '{sk}' in the Practical Competency Arena to convert it from unverified claim to tested proof."
            for sk in unverified_claims[:3]
        ] + [
            f"Build a focused mini-project covering missing requirement '{m['requirement']}'."
            for m in missing[:3]
        ]
        if not prep_recs:
            prep_recs = [f"Run an Adaptive Interview Coach round targeting {resolved_role}."]

        resume_imps = [
            "Ensure each technical bullet links the tool/language to a concrete deliverable and repository URL (without fabricating metrics)."
        ]
        if not resume:
            resume_imps.insert(0, "Upload your PDF resume so ATS & hiring requirement alignment can inspect real bullet content.")

        disclaimer = (
            "Explainable Simulation Notice: This breakdown reflects transparent criteria matching against your stored evidence "
            "and resume. SmartHire AI has no access to private employer ATS algorithms or recruiter decisions and does not guarantee shortlisting."
        )

        report = HiringDecisionReport(
            user_id=user_id,
            job_id=job.id if job else None,
            resume_id=resume.id if resume else None,
            target_role=resolved_role,
            overall_alignment=alignment,
            satisfied_requirements=satisfied,
            partially_satisfied=partial,
            missing_requirements=missing,
            unverified_claims=unverified_claims,
            evidence_quality=evidence_quality,
            preparation_recommendations=prep_recs,
            resume_improvements=resume_imps,
            disclaimer=disclaimer,
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)

        await self.log_execution(
            db, user_id, f"hiring-{report.id}",
            f"Explainable Hiring Decision Simulation for '{resolved_role}'",
            "SUCCESS", t0, f"Req skills: {len(required_skills)}", f"Alignment {alignment}%, {len(unverified_claims)} unverified claims",
        )
        return {
            "id": report.id,
            "target_role": report.target_role,
            "job_id": report.job_id,
            "resume_id": report.resume_id,
            "overall_alignment": report.overall_alignment,
            "satisfied_requirements": report.satisfied_requirements,
            "partially_satisfied": report.partially_satisfied,
            "missing_requirements": report.missing_requirements,
            "unverified_claims": report.unverified_claims,
            "evidence_quality": report.evidence_quality,
            "preparation_recommendations": report.preparation_recommendations,
            "resume_improvements": report.resume_improvements,
            "disclaimer": report.disclaimer,
            "created_at": report.created_at.isoformat(),
        }
