"""Career Outcome Learning Loop Agent: tracks real outcomes and analyzes patterns cleanly without conflating correlation and causation."""
import time
from typing import Any, Dict, List
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import (
    Application,
    CareerOutcomeEvent,
    CareerTwinSnapshot,
    InterviewResponse,
    Resume,
    SkillAssessmentSession,
    SkillEvidence,
)
from app.security import log_security_audit, sanitize_untrusted_text


EVENT_TO_APP_STATUS = {
    "submitted": "Applied",
    "assessment_invite": "Assessment",
    "interview_invite": "Interview",
    "offer_selected": "Selected",
    "rejected": "Rejected",
}


class CareerOutcomeLearningAgent(BaseAgent):
    name = "CareerOutcomeLearningAgent"

    async def record_event(
        self,
        user_id: int,
        application_id: int | None,
        event_type: str,
        resume_id: int | None,
        notes: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if application_id is not None:
            app = (
                await db.execute(select(Application).where(Application.id == application_id, Application.user_id == user_id))
            ).scalar_one_or_none()
            if not app:
                raise ValueError("Application not found for current user.")
            if event_type in EVENT_TO_APP_STATUS:
                app.status = EVENT_TO_APP_STATUS[event_type]

        if resume_id is not None:
            res = (
                await db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
            ).scalar_one_or_none()
            if not res:
                raise ValueError("Resume not found for current user.")

        snap = (
            await db.execute(
                select(CareerTwinSnapshot)
                .where(CareerTwinSnapshot.user_id == user_id)
                .order_by(CareerTwinSnapshot.recorded_at.desc())
            )
        ).scalars().first()

        ev = CareerOutcomeEvent(
            user_id=user_id,
            application_id=application_id,
            event_type=event_type.strip(),
            resume_id=resume_id,
            notes=sanitize_untrusted_text(notes, max_len=1000),
            snapshot_readiness=snap.readiness_score if snap else 0.0,
            snapshot_verified_score=snap.verified_skill_score if snap else 0.0,
        )
        db.add(ev)
        await log_security_audit(db, user_id, "OUTCOME_EVENT_RECORDED", f"event:{event_type}", "SUCCESS", ev.notes[:200])
        await db.commit()
        await db.refresh(ev)

        await self.log_execution(
            db, user_id, f"outcome-{ev.id}",
            f"Record career outcome '{ev.event_type}'",
            "SUCCESS", t0, f"App #{application_id or '-'}", f"Readiness@event={ev.snapshot_readiness}%",
        )
        return {
            "id": ev.id,
            "application_id": ev.application_id,
            "event_type": ev.event_type,
            "resume_id": ev.resume_id,
            "notes": ev.notes,
            "snapshot_readiness": ev.snapshot_readiness,
            "snapshot_verified_score": ev.snapshot_verified_score,
            "created_at": ev.created_at.isoformat(),
        }

    async def analyze_outcomes(self, user_id: int, db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        events = (
            await db.execute(
                select(CareerOutcomeEvent)
                .where(CareerOutcomeEvent.user_id == user_id)
                .order_by(CareerOutcomeEvent.created_at.desc())
                .limit(50)
            )
        ).scalars().all()
        apps = (await db.execute(select(Application).where(Application.user_id == user_id))).scalars().all()
        resumes = (await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))).scalars().all()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        avg_int = (await db.execute(select(func.avg(InterviewResponse.score)).where(InterviewResponse.user_id == user_id))).scalar() or 0.0
        avg_assess = (await db.execute(select(func.avg(SkillAssessmentSession.overall_score)).where(SkillAssessmentSession.user_id == user_id))).scalar() or 0.0

        status_counts: Dict[str, int] = {}
        for a in apps:
            status_counts[a.status] = status_counts.get(a.status, 0) + 1

        event_counts: Dict[str, int] = {}
        for e in events:
            event_counts[e.event_type] = event_counts.get(e.event_type, 0) + 1

        total_submitted = sum(status_counts.get(k, 0) for k in ("Applied", "Assessment", "Interview", "Selected", "Rejected"))
        interview_or_offer = status_counts.get("Interview", 0) + status_counts.get("Selected", 0)
        response_rate = round((interview_or_offer / max(1, total_submitted)) * 100.0, 1) if total_submitted else 0.0

        verified_count = sum(1 for e in evidences if e.verification_status in ("verified", "tested"))
        patterns: List[str] = []
        recommendations: List[str] = []

        if total_submitted == 0 and not events:
            patterns.append("Insufficient outcome volume yet — log submitted applications and responses to unlock empirical conversion patterns.")
            recommendations.append("Track at least 5 real applications through Saved -> Applied -> Assessment/Interview in the Application Tracker or Outcome Loop.")
        else:
            patterns.append(
                f"Observed {total_submitted} submitted application(s) with {interview_or_offer} interview/offer stage progression(s) ({response_rate}% observed rate)."
            )
            if verified_count > 0:
                patterns.append(f"Co-occurring factor: {verified_count} skill(s) currently hold tested/verified evidence; sample size must grow before inferring impact.")
            if resumes:
                patterns.append(f"Latest tracked resume version '{resumes[0].filename}' holds ATS score {resumes[0].ats_score}%.")
            if status_counts.get("Rejected", 0) > status_counts.get("Interview", 0):
                recommendations.append("Compare rejected roles in the Explainable Hiring Simulator to check whether missing required skills or unverified claims overlap.")
            if float(avg_assess) < 70.0:
                recommendations.append("Raise Practical Competency Arena scores above 75% to strengthen documented evidence before submitting more applications.")
            if float(avg_int) < 70.0 and status_counts.get("Interview", 0) > 0:
                recommendations.append("Focus on Adaptive Interview Coach rounds targeting technical accuracy and concise STAR framing.")

        if not recommendations:
            recommendations.append("Continue logging each employer response alongside the resume version used so correlation trends become clearer over time.")

        causation_notice = (
            "Correlation vs. Causation Notice: SmartHire observes co-occurring patterns across your resume ATS scores, "
            "verified skills, assessment results, and employer responses. Co-occurrence does NOT prove that a specific skill or resume "
            "caused an interview invitation or rejection — external market timing, headcount, and unseen screening factors also apply."
        )

        await self.log_execution(
            db, user_id, f"outcome-insights-{int(t0)}",
            "Analyze Personal Career Outcome Learning Loop",
            "SUCCESS", t0, f"{len(apps)} apps, {len(events)} events", f"Response rate={response_rate}%",
        )
        return {
            "summary": {
                "total_applications": len(apps),
                "total_submitted": total_submitted,
                "interview_or_offer_count": interview_or_offer,
                "observed_progression_rate": response_rate,
                "verified_skills_count": verified_count,
                "resume_versions_count": len(resumes),
                "avg_assessment_score": round(float(avg_assess), 1),
                "avg_interview_score": round(float(avg_int), 1),
            },
            "application_funnel": status_counts,
            "event_counts": event_counts,
            "observed_patterns": patterns,
            "recommendations": recommendations,
            "correlation_vs_causation_notice": causation_notice,
            "recent_events": [
                {
                    "id": e.id,
                    "application_id": e.application_id,
                    "event_type": e.event_type,
                    "resume_id": e.resume_id,
                    "notes": e.notes,
                    "snapshot_readiness": e.snapshot_readiness,
                    "snapshot_verified_score": e.snapshot_verified_score,
                    "created_at": e.created_at.isoformat(),
                }
                for e in events[:20]
            ],
        }
