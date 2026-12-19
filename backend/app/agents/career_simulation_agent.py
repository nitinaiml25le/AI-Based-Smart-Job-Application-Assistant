"""Career Simulation Agent: Career Twin and What-If scenario modeling with transparent estimates."""
from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import (
    Application,
    CareerSimulation,
    CareerTwinSnapshot,
    InterviewResponse,
    JobMatch,
    LearningSprintTask,
    Resume,
    Skill,
    SkillAssessmentSession,
    SkillEvidence,
    StudentProfile,
)
from app.services.matching_service import compute_placement_readiness, compute_transparent_match


ROLE_BENCHMARKS: Dict[str, Dict[str, Any]] = {
    "AI / Machine Learning Engineer": {
        "required": ["Python", "Machine Learning", "PyTorch", "SQL", "Git", "Data Structures"],
        "preferred": ["FastAPI", "NLP", "Docker", "Pandas"],
        "hours_per_skill": 18,
    },
    "Full-Stack Software Engineer": {
        "required": ["React", "TypeScript", "JavaScript", "Python", "SQL", "REST API", "Git"],
        "preferred": ["FastAPI", "Docker", "Tailwind CSS", "PostgreSQL"],
        "hours_per_skill": 15,
    },
    "Backend & Cloud Engineer": {
        "required": ["Python", "FastAPI", "SQL", "REST API", "Docker", "Git", "Linux"],
        "preferred": ["Redis", "Kubernetes", "AWS", "PostgreSQL"],
        "hours_per_skill": 16,
    },
    "Data Analyst / BI Associate": {
        "required": ["SQL", "Python", "Pandas", "Data Visualization", "Statistics"],
        "preferred": ["Excel", "PowerBI", "PostgreSQL", "Git"],
        "hours_per_skill": 14,
    },
}


def _find_benchmark(role: str) -> Dict[str, Any]:
    rl = role.lower()
    if "ai" in rl or "ml" in rl or "machine" in rl or "nlp" in rl:
        return ROLE_BENCHMARKS["AI / Machine Learning Engineer"]
    if "data" in rl or "analyst" in rl:
        return ROLE_BENCHMARKS["Data Analyst / BI Associate"]
    if "backend" in rl or "cloud" in rl or "devops" in rl:
        return ROLE_BENCHMARKS["Backend & Cloud Engineer"]
    return ROLE_BENCHMARKS["Full-Stack Software Engineer"]


class CareerSimulationAgent(BaseAgent):
    name = "CareerSimulationAgent"

    async def recalculate_twin(
        self,
        user_id: int,
        db: AsyncSession,
        target_role: str = "",
        reason: str = "Manual twin synchronization",
    ) -> Dict[str, Any]:
        """Recompute and persist the student's evolving Personal Career Digital Twin snapshot."""
        t0 = time.perf_counter()
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        skills = [s.name for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()]
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        latest_resume = (
            await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))
        ).scalars().first()
        avg_int = (
            await db.execute(select(func.avg(InterviewResponse.score)).where(InterviewResponse.user_id == user_id))
        ).scalar() or 0.0
        avg_match = (
            await db.execute(select(func.avg(JobMatch.compatibility_score)).where(JobMatch.user_id == user_id))
        ).scalar() or 0.0
        avg_assess = (
            await db.execute(select(func.avg(SkillAssessmentSession.overall_score)).where(SkillAssessmentSession.user_id == user_id))
        ).scalar() or 0.0
        sprint_tasks = (
            await db.execute(select(LearningSprintTask).where(LearningSprintTask.user_id == user_id))
        ).scalars().all()
        apps = (await db.execute(select(Application).where(Application.user_id == user_id))).scalars().all()

        resolved_role = (
            target_role.strip()
            or (prof.preferred_roles[0] if prof and prof.preferred_roles else "")
            or "AI / Machine Learning Engineer"
        )
        all_skills = list(dict.fromkeys(skills + ((prof.programming_languages or []) if prof else [])))

        claimed = [e for e in evidences if e.verification_status == "claimed"]
        documented = [e for e in evidences if e.verification_status == "documented"]
        tested = [e for e in evidences if e.verification_status == "tested"]
        verified = [e for e in evidences if e.verification_status == "verified"]

        total_ev = len(evidences)
        verified_skill_score = (
            round(
                (len(verified) * 1.0 + len(tested) * 0.75 + len(documented) * 0.45 + len(claimed) * 0.15)
                / max(1, total_ev)
                * 100.0,
                1,
            )
            if total_ev
            else 0.0
        )

        readiness_obj = compute_placement_readiness(
            skill_count=len(all_skills),
            has_resume=latest_resume is not None,
            ats_score=latest_resume.ats_score if latest_resume else 0.0,
            project_count=len(prof.projects) if prof and prof.projects else 0,
            cert_count=len(prof.certifications) if prof and prof.certifications else 0,
            avg_interview_score=float(avg_int),
            avg_job_compatibility=float(avg_match),
        )
        # Blend in verified evidence & competency assessment transparently
        twin_readiness = round(
            min(
                100.0,
                readiness_obj["total_score"] * 0.75 + verified_skill_score * 0.15 + float(avg_assess) * 0.10,
            ),
            1,
        )

        completed_tasks = sum(1 for t in sprint_tasks if t.is_completed)
        sprint_progress = round(completed_tasks / len(sprint_tasks) * 100.0, 1) if sprint_tasks else 0.0

        app_stats: Dict[str, int] = {}
        for a in apps:
            app_stats[a.status] = app_stats.get(a.status, 0) + 1

        warnings: List[str] = []
        if claimed:
            warnings.append(
                f"{len(claimed)} skill(s) remain 'claimed' without project or test evidence: "
                + ", ".join(e.skill_name for e in claimed[:4])
            )
        if not latest_resume:
            warnings.append("No PDF resume uploaded yet — ATS & hiring alignment relies only on profile text.")
        if float(avg_assess) == 0.0:
            warnings.append("Complete at least one Practical Competency Arena session to convert claimed skills to tested/verified.")
        if float(avg_int) == 0.0:
            warnings.append("No mock interview rounds evaluated yet — interview readiness is unmeasured.")

        actions: List[str] = []
        if claimed:
            actions.append(f"Submit practical evidence or Arena challenge for {claimed[0].skill_name}.")
        if not (prof and prof.projects):
            actions.append("Add at least 2 structured projects with GitHub URLs to your Student Profile.")
        if sprint_progress < 50.0:
            actions.append("Launch or advance a Goal-Driven Career Mission to raise weekly consistency.")
        if not actions:
            actions.append(f"Run an Explainable Hiring Simulation against your target role ({resolved_role}).")

        formula = {
            "twin_readiness_formula": "0.75 * BaseReadiness + 0.15 * VerifiedSkillScore + 0.10 * CompetencyArenaAvg",
            "verified_skill_formula": "(Verified*1.0 + Tested*0.75 + Documented*0.45 + Claimed*0.15) / TotalSkills * 100",
            "inputs": {
                "base_readiness": readiness_obj["total_score"],
                "verified_skill_score": verified_skill_score,
                "competency_arena_avg": round(float(avg_assess), 1),
                "interview_avg": round(float(avg_int), 1),
                "sprint_progress": sprint_progress,
                "skill_count": len(all_skills),
            },
            "trigger_reason": reason,
        }

        snap = CareerTwinSnapshot(
            user_id=user_id,
            target_role=resolved_role,
            readiness_score=twin_readiness,
            verified_skill_score=verified_skill_score,
            claimed_count=len(claimed),
            documented_count=len(documented),
            tested_count=len(tested),
            verified_count=len(verified),
            interview_avg=round(float(avg_int), 1),
            sprint_progress=sprint_progress,
            application_stats=app_stats,
            missing_evidence_warnings=warnings,
            recommended_actions=actions,
            formula_breakdown=formula,
        )
        db.add(snap)
        await db.commit()
        await db.refresh(snap)

        await self.log_execution(
            db, user_id, f"twin-{snap.id}",
            "Recalculate Personal Career Digital Twin",
            "SUCCESS", t0, reason,
            f"Twin Readiness {twin_readiness}%, VerifiedScore {verified_skill_score}%",
        )
        return await self.get_digital_twin_state(user_id, db, target_role=resolved_role)

    async def get_digital_twin_state(
        self,
        user_id: int,
        db: AsyncSession,
        target_role: str = "",
    ) -> Dict[str, Any]:
        snaps = (
            await db.execute(
                select(CareerTwinSnapshot)
                .where(CareerTwinSnapshot.user_id == user_id)
                .order_by(CareerTwinSnapshot.recorded_at.desc())
                .limit(12)
            )
        ).scalars().all()
        if not snaps:
            return await self.recalculate_twin(user_id, db, target_role=target_role, reason="Initial twin state bootstrap")

        latest = snaps[0]
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        skills = [s.name for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()]
        all_skills = list(dict.fromkeys(skills + ((prof.programming_languages or []) if prof else [])))

        resolved_role = target_role.strip() or latest.target_role or "AI / Machine Learning Engineer"
        bench = _find_benchmark(resolved_role)
        role_match = compute_transparent_match(
            student_skills=all_skills,
            preferred_locations=(prof.preferred_locations or []) if prof else [],
            experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
            degree=(prof.degree or "B.Tech") if prof else "B.Tech",
            required_skills=bench["required"],
            preferred_skills=bench["preferred"],
            job_location="Remote",
            job_type="Fresher",
        )

        # Alternative role benchmarks using verified vs claimed skills
        alt_comparisons = []
        for rname, rb in ROLE_BENCHMARKS.items():
            rm = compute_transparent_match(
                student_skills=all_skills,
                preferred_locations=(prof.preferred_locations or []) if prof else [],
                experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
                degree=(prof.degree or "B.Tech") if prof else "B.Tech",
                required_skills=rb["required"],
                preferred_skills=rb["preferred"],
                job_location="Remote",
                job_type="Fresher",
            )
            alt_comparisons.append({
                "role": rname,
                "compatibility_score": rm["compatibility_score"],
                "missing_skills": rm["missing_skills"],
            })

        return {
            "snapshot_id": latest.id,
            "target_role": resolved_role,
            "readiness_score": latest.readiness_score,
            "verified_skill_score": latest.verified_skill_score,
            "target_role_match": role_match["compatibility_score"],
            "target_role_missing_skills": role_match["missing_skills"],
            "skill_tiers": {
                "claimed": [e.skill_name for e in evidences if e.verification_status == "claimed"],
                "documented": [e.skill_name for e in evidences if e.verification_status == "documented"],
                "tested": [e.skill_name for e in evidences if e.verification_status == "tested"],
                "verified": [e.skill_name for e in evidences if e.verification_status == "verified"],
            },
            "counts": {
                "claimed": latest.claimed_count,
                "documented": latest.documented_count,
                "tested": latest.tested_count,
                "verified": latest.verified_count,
                "projects": len(prof.projects) if prof and prof.projects else 0,
            },
            "interview_avg": latest.interview_avg,
            "sprint_progress": latest.sprint_progress,
            "application_stats": latest.application_stats,
            "missing_evidence_warnings": latest.missing_evidence_warnings,
            "recommended_actions": latest.recommended_actions,
            "formula_breakdown": latest.formula_breakdown,
            "alternative_roles": alt_comparisons,
            "readiness_trend": [
                {
                    "id": s.id,
                    "readiness_score": s.readiness_score,
                    "verified_skill_score": s.verified_skill_score,
                    "recorded_at": s.recorded_at.isoformat(),
                }
                for s in reversed(snaps)
            ],
            "disclaimer": (
                "Career Digital Twin scores reflect transparent evidence-weighted formulas over your stored profile, "
                "assessments, and applications. They are educational estimates, not guaranteed hiring outcomes."
            ),
            "recorded_at": latest.recorded_at.isoformat(),
        }

    async def simulate(
        self,
        user_id: int,
        scenario_name: str,
        target_role: str,
        horizon_days: int,
        added_skills: List[str],
        added_projects_count: int,
        dsa_boost: bool,
        alternative_roles: List[str],
        db: AsyncSession,
        improved_assessment_score: Optional[float] = None,
        new_target_role: Optional[str] = None,
    ) -> Dict[str, Any]:
        effective_role = (new_target_role or "").strip() or target_role
        t0 = time.perf_counter()
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        skills = [s.name for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()]
        latest_resume = (await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))).scalars().first()
        avg_int = (await db.execute(select(func.avg(InterviewResponse.score)).where(InterviewResponse.user_id == user_id))).scalar() or 0.0
        avg_match = (await db.execute(select(func.avg(JobMatch.compatibility_score)).where(JobMatch.user_id == user_id))).scalar() or 0.0

        current_skills = list(dict.fromkeys(skills + ((prof.programming_languages or []) if prof else [])))
        bench = _find_benchmark(effective_role)

        # Baseline readiness & role match
        baseline_readiness_obj = compute_placement_readiness(
            skill_count=len(current_skills),
            has_resume=latest_resume is not None,
            ats_score=latest_resume.ats_score if latest_resume else 0.0,
            project_count=len(prof.projects) if prof and prof.projects else 0,
            cert_count=len(prof.certifications) if prof and prof.certifications else 0,
            avg_interview_score=float(avg_int),
            avg_job_compatibility=float(avg_match),
        )
        base_match_obj = compute_transparent_match(
            student_skills=current_skills,
            preferred_locations=(prof.preferred_locations or []) if prof else [],
            experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
            degree=(prof.degree or "B.Tech") if prof else "B.Tech",
            required_skills=bench["required"],
            preferred_skills=bench["preferred"],
            job_location="Remote",
            job_type="Fresher",
        )

        # Simulated skill pool
        sim_skills = list(dict.fromkeys(current_skills + [s.strip() for s in added_skills if s.strip()]))
        if dsa_boost and all("data structure" not in s.lower() and "dsa" not in s.lower() for s in sim_skills):
            sim_skills.append("Data Structures")

        sim_match_obj = compute_transparent_match(
            student_skills=sim_skills,
            preferred_locations=(prof.preferred_locations or []) if prof else [],
            experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
            degree=(prof.degree or "B.Tech") if prof else "B.Tech",
            required_skills=bench["required"],
            preferred_skills=bench["preferred"],
            job_location="Remote",
            job_type="Fresher",
        )

        # Estimate readiness delta (capped transparently at 96)
        horizon_bonus = min(8.0, horizon_days / 15.0)
        sim_int = min(92.0, float(avg_int or 55.0) + horizon_bonus)
        if improved_assessment_score is not None:
            sim_int = round(max(sim_int, min(95.0, float(improved_assessment_score))), 1)
        sim_readiness_obj = compute_placement_readiness(
            skill_count=len(sim_skills),
            has_resume=latest_resume is not None,
            ats_score=min(92.0, (latest_resume.ats_score if latest_resume else 45.0) + (5.0 if added_projects_count > 0 else 0.0)),
            project_count=(len(prof.projects) if prof and prof.projects else 0) + added_projects_count,
            cert_count=len(prof.certifications) if prof and prof.certifications else 0,
            avg_interview_score=sim_int,
            avg_job_compatibility=sim_match_obj["compatibility_score"],
        )

        new_skill_count = len([s for s in added_skills if s.strip() and s.strip().lower() not in {x.lower() for x in current_skills}])
        est_hours = new_skill_count * bench["hours_per_skill"] + added_projects_count * 24 + (25 if dsa_boost else 0) + int(horizon_days * 0.5)

        remaining_gaps = sim_match_obj["missing_skills"]
        learning_seq = [
            f"Step {i + 1}: Learn & build a mini-artifact in {sk} (~{bench['hours_per_skill']}h)"
            for i, sk in enumerate((added_skills + remaining_gaps)[:5])
        ]
        if added_projects_count > 0:
            learning_seq.append(f"Build & document {added_projects_count} applied portfolio project(s) with measurable benchmarks.")
        if dsa_boost:
            learning_seq.append("Complete targeted Data Structures & Algorithms practice (40 curated problems).")

        # Compare alternative career paths
        compare_roles = list(dict.fromkeys([effective_role] + [r for r in alternative_roles if r.strip()] + ["Full-Stack Software Engineer", "AI / Machine Learning Engineer"]))[:4]
        comparisons = []
        for rname in compare_roles:
            rb = _find_benchmark(rname)
            bm = compute_transparent_match(
                student_skills=current_skills,
                preferred_locations=(prof.preferred_locations or []) if prof else [],
                experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
                degree=(prof.degree or "B.Tech") if prof else "B.Tech",
                required_skills=rb["required"],
                preferred_skills=rb["preferred"],
                job_location="Remote",
                job_type="Fresher",
            )
            sm = compute_transparent_match(
                student_skills=sim_skills,
                preferred_locations=(prof.preferred_locations or []) if prof else [],
                experience_level=(prof.experience_level or "Fresher") if prof else "Fresher",
                degree=(prof.degree or "B.Tech") if prof else "B.Tech",
                required_skills=rb["required"],
                preferred_skills=rb["preferred"],
                job_location="Remote",
                job_type="Fresher",
            )
            comparisons.append({
                "role": rname,
                "current_match": bm["compatibility_score"],
                "simulated_match": sm["compatibility_score"],
                "delta": round(sm["compatibility_score"] - bm["compatibility_score"], 1),
                "remaining_gaps": sm["missing_skills"],
            })

        disclaimer = (
            "All Career Twin projections are deterministic educational estimates based on your current profile, "
            "simulated skill/project additions, and role benchmarks. They do NOT guarantee job offers or placement."
        )

        sim = CareerSimulation(
            user_id=user_id,
            scenario_name=scenario_name,
            target_role=effective_role,
            horizon_days=horizon_days,
            added_skills=added_skills,
            added_projects_count=added_projects_count,
            dsa_boost=dsa_boost,
            baseline_readiness=baseline_readiness_obj["total_score"],
            simulated_readiness=sim_readiness_obj["total_score"],
            baseline_role_match=base_match_obj["compatibility_score"],
            simulated_role_match=sim_match_obj["compatibility_score"],
            estimated_effort_hours=est_hours,
            remaining_gaps=remaining_gaps,
            learning_sequence=learning_seq,
            path_comparisons=comparisons,
            disclaimer=disclaimer,
        )
        db.add(sim)
        await db.commit()
        await db.refresh(sim)

        await self.log_execution(
            db, user_id, f"sim-{sim.id}",
            f"Run Career Twin simulation '{scenario_name}'",
            "SUCCESS", t0,
            f"Role: {target_role}, +{len(added_skills)} skills, +{added_projects_count} projects",
            f"Match {sim.baseline_role_match}% -> {sim.simulated_role_match}%, Readiness {sim.baseline_readiness} -> {sim.simulated_readiness}",
        )

        return {
            "id": sim.id,
            "scenario_name": sim.scenario_name,
            "target_role": sim.target_role,
            "horizon_days": sim.horizon_days,
            "current_skills": current_skills,
            "target_requirements": bench["required"] + bench["preferred"],
            "added_skills": sim.added_skills,
            "added_projects_count": sim.added_projects_count,
            "dsa_boost": sim.dsa_boost,
            "baseline_readiness": sim.baseline_readiness,
            "simulated_readiness": sim.simulated_readiness,
            "baseline_role_match": sim.baseline_role_match,
            "simulated_role_match": sim.simulated_role_match,
            "estimated_effort_hours": sim.estimated_effort_hours,
            "remaining_gaps": sim.remaining_gaps,
            "learning_sequence": sim.learning_sequence,
            "path_comparisons": sim.path_comparisons,
            "disclaimer": sim.disclaimer,
            "created_at": sim.created_at.isoformat(),
        }
