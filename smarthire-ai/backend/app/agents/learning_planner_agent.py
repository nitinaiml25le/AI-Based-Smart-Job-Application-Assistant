"""Adaptive Learning Planner & Autonomous Career Mission Agent."""
from datetime import datetime, timedelta, timezone
import re
import time
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import (
    LearningSprint,
    LearningSprintTask,
    SkillAssessmentSession,
    SkillEvidence,
    SkillGapReport,
)
from app.security import log_security_audit, sanitize_untrusted_text


class AdaptiveLearningPlannerAgent(BaseAgent):
    name = "AdaptiveLearningPlannerAgent"

    async def create_sprint(
        self,
        user_id: int,
        target_role: str,
        duration_days: int,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        days = duration_days if duration_days in {7, 30, 90} else 7

        gap = (
            await db.execute(select(SkillGapReport).where(SkillGapReport.user_id == user_id).order_by(SkillGapReport.created_at.desc()))
        ).scalars().first()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        assessments = (
            await db.execute(select(SkillAssessmentSession).where(SkillAssessmentSession.user_id == user_id).order_by(SkillAssessmentSession.created_at.desc()))
        ).scalars().all()

        # Prioritize weak skills from assessments + missing skills from gap report + unverified skills
        weak_from_tests = [w for a in assessments[:3] for w in (a.weak_concepts or [])]
        missing_from_gap = list(gap.missing_skills or []) if gap else []
        claimed_only = [e.skill_name for e in evidences if e.verification_status == "claimed"]

        focus_skills = list(dict.fromkeys(missing_from_gap + claimed_only + ["Python", "SQL", "System Design"]))[:4]

        sprint = LearningSprint(
            user_id=user_id,
            title=f"{days}-Day Adaptive Sprint: {target_role}",
            target_role=target_role,
            duration_days=days,
            focus_skills=focus_skills,
            checkpoint_summary=f"Focused on {', '.join(focus_skills)} with practical mini-projects & reassessment checkpoints.",
            goal_prompt=f"{days}-day structured sprint for {target_role}",
            execution_state="active",
            requires_approval=False,
            approved_by_user=True,
            progress_history=[{"event": "mission_created", "at": datetime.now(timezone.utc).isoformat(), "pct": 0.0}],
            deadline_at=datetime.now(timezone.utc) + timedelta(days=days),
        )
        db.add(sprint)
        await db.flush()

        tasks: List[LearningSprintTask] = []
        # Generate concise, actionable daily/milestone tasks (7 tasks for 7d, 10 milestones for 30d, 12 milestones for 90d)
        step_days = list(range(1, 8)) if days == 7 else ([1, 3, 6, 9, 12, 15, 18, 22, 26, 30] if days == 30 else [1, 7, 14, 21, 30, 40, 50, 60, 70, 80, 85, 90])

        prev_task_id: Optional[int] = None
        for idx, day_num in enumerate(step_days):
            sk = focus_skills[idx % len(focus_skills)]
            is_checkpoint = False
            if idx == len(step_days) - 1:
                ttype, title = "reassessment", f"Day {day_num} Checkpoint: Adaptive Lab Reassessment"
                desc = f"Retake the Adaptive Skill Verification Lab for {focus_skills[0]} to verify score improvement."
                is_checkpoint = True
            elif idx % 3 == 2:
                ttype, title = "mini_project", f"Day {day_num} Mini-Project: Applied {sk} Deliverable"
                desc = f"Build and push a focused {sk} module to GitHub and link it in the Skill Evidence Graph."
            elif idx % 3 == 1:
                ttype, title = "checkpoint", f"Day {day_num} Practice Drill: {sk} Problem Set"
                desc = f"Solve 3 applied exercises in {sk}" + (f" focusing on {weak_from_tests[0]}" if weak_from_tests else ".")
                is_checkpoint = True
            else:
                ttype, title = "practice", f"Day {day_num} Concept Deep-Dive: {sk}"
                desc = f"Study core patterns and failure modes in {sk} aligned to {target_role}."

            t = LearningSprintTask(
                sprint_id=sprint.id,
                user_id=user_id,
                day_number=day_num,
                skill_name=sk,
                task_type=ttype,
                title=title,
                description=desc,
                estimated_minutes=60 if ttype == "mini_project" else 45,
                depends_on_task_id=prev_task_id if is_checkpoint else None,
                checkpoint_gate=is_checkpoint,
                requires_approval=(idx == len(step_days) - 1),
                approved_by_user=not (idx == len(step_days) - 1),
            )
            db.add(t)
            await db.flush()
            prev_task_id = t.id
            tasks.append(t)

        await db.commit()
        for t in tasks:
            await db.refresh(t)

        await self.log_execution(
            db, user_id, f"sprint-{sprint.id}",
            f"Create {days}-day adaptive learning sprint",
            "SUCCESS", t0, f"Focus: {focus_skills}", f"Created {len(tasks)} tasks",
        )
        return self._serialize(sprint, tasks)

    async def create_mission_from_goal(
        self,
        user_id: int,
        goal_prompt: str,
        target_role: str,
        duration_days: Optional[int],
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """v3.0 Innovation B: Convert a natural-language career goal into an execution-state mission with dependencies & approval gates."""
        t0 = time.perf_counter()
        clean_goal = sanitize_untrusted_text(goal_prompt, max_len=500)
        # Extract duration from prompt if not passed explicitly (e.g., "in 45 days")
        parsed_days = duration_days
        if parsed_days is None:
            m = re.search(r"(\d{1,3})\s*(?:day|days|d)\b", clean_goal.lower())
            if m:
                parsed_days = max(7, min(180, int(m.group(1))))
            else:
                w = re.search(r"(\d{1,2})\s*(?:week|weeks|w)\b", clean_goal.lower())
                parsed_days = max(7, min(180, int(w.group(1)) * 7)) if w else 45

        resolved_role = target_role.strip()
        if not resolved_role:
            gl = clean_goal.lower()
            if "python" in gl:
                resolved_role = "Python Developer Intern" if "intern" in gl else "Python Backend Engineer"
            elif "ai" in gl or "ml" in gl or "machine learning" in gl:
                resolved_role = "AI / ML Engineer Intern" if "intern" in gl else "AI / Machine Learning Engineer"
            elif "full" in gl or "react" in gl:
                resolved_role = "Full-Stack Developer"
            elif "data" in gl or "sql" in gl:
                resolved_role = "Data Analyst / SQL Engineer"
            else:
                resolved_role = "Software Developer Intern"

        gap = (
            await db.execute(select(SkillGapReport).where(SkillGapReport.user_id == user_id).order_by(SkillGapReport.created_at.desc()))
        ).scalars().first()
        evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))).scalars().all()
        claimed_only = [e.skill_name for e in evidences if e.verification_status == "claimed"]
        missing_from_gap = list(gap.missing_skills or []) if gap else []

        inferred = []
        for cand in ["Python", "SQL", "FastAPI", "Data Structures", "Machine Learning", "React", "Git", "Docker"]:
            if cand.lower() in clean_goal.lower() or cand.lower() in resolved_role.lower():
                inferred.append(cand)
        focus_skills = list(dict.fromkeys(inferred + missing_from_gap + claimed_only + ["Python", "SQL", "Data Structures"]))[:4]

        mission = LearningSprint(
            user_id=user_id,
            title=f"Mission ({parsed_days}d): {resolved_role}",
            target_role=resolved_role,
            duration_days=parsed_days,
            focus_skills=focus_skills,
            checkpoint_summary=(
                f"Goal-driven mission decomposed into weekly checkpoints for {', '.join(focus_skills)}. "
                "Requires your approval at the final readiness gate."
            ),
            goal_prompt=clean_goal,
            execution_state="active",
            requires_approval=True,
            approved_by_user=False,
            progress_history=[{"event": "mission_planned", "goal": clean_goal, "at": datetime.now(timezone.utc).isoformat(), "pct": 0.0}],
            deadline_at=datetime.now(timezone.utc) + timedelta(days=parsed_days),
        )
        db.add(mission)
        await db.flush()

        # Weekly cadence over parsed_days (capped cleanly at 8-12 structured tasks with explicit dependencies)
        total_weeks = max(2, min(8, (parsed_days + 6) // 7))
        tasks: List[LearningSprintTask] = []
        prev_id: Optional[int] = None
        for wk in range(1, total_weeks + 1):
            day_start = min(parsed_days, (wk - 1) * 7 + 1)
            day_end = min(parsed_days, wk * 7)
            sk = focus_skills[(wk - 1) % len(focus_skills)]

            # Core practical build/study task
            t_build = LearningSprintTask(
                sprint_id=mission.id,
                user_id=user_id,
                day_number=day_start,
                skill_name=sk,
                task_type="mini_project" if wk % 2 == 0 else "practice",
                title=f"Week {wk} Build: {sk} Competency Deliverable",
                description=f"Build an applied {sk} module tailored to '{clean_goal}' and push verifiable code.",
                estimated_minutes=60,
                depends_on_task_id=prev_id,
                checkpoint_gate=False,
                requires_approval=False,
                approved_by_user=True,
            )
            db.add(t_build)
            await db.flush()
            tasks.append(t_build)

            # Dependent weekly checkpoint / assessment gate
            is_final = wk == total_weeks
            t_check = LearningSprintTask(
                sprint_id=mission.id,
                user_id=user_id,
                day_number=day_end,
                skill_name=sk,
                task_type="reassessment" if is_final else "checkpoint",
                title=f"Week {wk} {'Final Approval Gate' if is_final else 'Arena Checkpoint'}: {sk}",
                description=(
                    "Complete Competency Arena verification & confirm mission readiness before submitting external applications."
                    if is_final
                    else f"Verify {sk} mastery in Practical Competency Arena before unlocking Week {wk + 1}."
                ),
                estimated_minutes=40,
                depends_on_task_id=t_build.id,
                checkpoint_gate=True,
                requires_approval=is_final,
                approved_by_user=not is_final,
            )
            db.add(t_check)
            await db.flush()
            tasks.append(t_check)
            prev_id = t_check.id

        await log_security_audit(db, user_id, "MISSION_CREATED", f"mission:{mission.id}", "SUCCESS", clean_goal)
        await db.commit()
        await db.refresh(mission)
        await self.log_execution(
            db, user_id, f"mission-{mission.id}",
            "Plan goal-driven autonomous career mission",
            "SUCCESS", t0, clean_goal, f"Planned {len(tasks)} dependent tasks across {total_weeks} weeks",
        )
        return self._serialize(mission, tasks)

    async def approve_mission_gate(
        self, user_id: int, sprint_id: int, approved: bool, db: AsyncSession
    ) -> Dict[str, Any]:
        sprint = (
            await db.execute(select(LearningSprint).where(LearningSprint.id == sprint_id, LearningSprint.user_id == user_id))
        ).scalar_one_or_none()
        if not sprint:
            raise ValueError("Career mission not found.")
        tasks = (
            await db.execute(
                select(LearningSprintTask)
                .where(LearningSprintTask.sprint_id == sprint.id)
                .order_by(LearningSprintTask.day_number.asc(), LearningSprintTask.id.asc())
            )
        ).scalars().all()
        sprint.approved_by_user = approved
        sprint.execution_state = "completed" if approved and all(t.is_completed for t in tasks[:-1]) else ("active" if approved else "awaiting_approval")
        for t in tasks:
            if t.requires_approval:
                t.approved_by_user = approved
                if approved:
                    t.is_completed = True
        hist = list(sprint.progress_history or [])
        hist.append({"event": "approval_gate", "approved": approved, "at": datetime.now(timezone.utc).isoformat()})
        sprint.progress_history = hist[-20:]
        await log_security_audit(db, user_id, "MISSION_APPROVAL_GATE", f"mission:{sprint.id}", "SUCCESS", f"approved={approved}")
        await db.commit()
        await db.refresh(sprint)
        return self._serialize(sprint, tasks)

    async def toggle_task(self, user_id: int, task_id: int, is_completed: bool, db: AsyncSession) -> Dict[str, Any]:
        task = (
            await db.execute(
                select(LearningSprintTask).where(LearningSprintTask.id == task_id, LearningSprintTask.user_id == user_id)
            )
        ).scalar_one_or_none()
        if not task:
            raise ValueError("Sprint task not found.")

        if is_completed and task.depends_on_task_id:
            dep = (
                await db.execute(
                    select(LearningSprintTask).where(
                        LearningSprintTask.id == task.depends_on_task_id,
                        LearningSprintTask.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if dep and not dep.is_completed:
                raise ValueError(f"Complete prerequisite task first: '{dep.title}'")

        if is_completed and task.requires_approval and not task.approved_by_user:
            sprint = (await db.execute(select(LearningSprint).where(LearningSprint.id == task.sprint_id))).scalar_one()
            sprint.execution_state = "awaiting_approval"
            await db.commit()
            raise ValueError("Final checkpoint requires explicit user approval via the Approval Gate.")

        task.is_completed = is_completed
        sprint = (await db.execute(select(LearningSprint).where(LearningSprint.id == task.sprint_id))).scalar_one()
        tasks = (
            await db.execute(
                select(LearningSprintTask)
                .where(LearningSprintTask.sprint_id == sprint.id)
                .order_by(LearningSprintTask.day_number.asc(), LearningSprintTask.id.asc())
            )
        ).scalars().all()
        completed_count = sum(1 for t in tasks if t.is_completed)
        pct = round(completed_count / len(tasks) * 100.0, 1) if tasks else 0.0
        hist = list(sprint.progress_history or [])
        hist.append({"event": "task_toggled", "task_id": task.id, "pct": pct, "at": datetime.now(timezone.utc).isoformat()})
        sprint.progress_history = hist[-25:]
        if completed_count == len(tasks) and (not sprint.requires_approval or sprint.approved_by_user):
            sprint.execution_state = "completed"
        elif any(t.requires_approval and not t.approved_by_user for t in tasks) and completed_count == len(tasks) - 1:
            sprint.execution_state = "awaiting_approval"
        else:
            sprint.execution_state = "active"
        await db.commit()
        await db.refresh(sprint)
        return self._serialize(sprint, tasks)

    async def recalibrate_sprint(self, user_id: int, sprint_id: int, db: AsyncSession) -> Dict[str, Any]:
        """Automatically adapt uncompleted sprint tasks based on latest assessment scores & weak concepts."""
        t0 = time.perf_counter()
        sprint = (
            await db.execute(select(LearningSprint).where(LearningSprint.id == sprint_id, LearningSprint.user_id == user_id))
        ).scalar_one_or_none()
        if not sprint:
            raise ValueError("Learning sprint not found.")

        tasks = (
            await db.execute(
                select(LearningSprintTask)
                .where(LearningSprintTask.sprint_id == sprint.id)
                .order_by(LearningSprintTask.day_number.asc())
            )
        ).scalars().all()

        latest_assess = (
            await db.execute(
                select(SkillAssessmentSession)
                .where(SkillAssessmentSession.user_id == user_id)
                .order_by(SkillAssessmentSession.created_at.desc())
            )
        ).scalars().first()

        weak_concepts = list(latest_assess.weak_concepts or []) if latest_assess else []
        score = float(latest_assess.overall_score or 0.0) if latest_assess else 0.0
        assessed_skill = latest_assess.skill_name if latest_assess else (sprint.focus_skills[0] if sprint.focus_skills else "Python")

        adapted_count = 0
        for t in tasks:
            if not t.is_completed:
                if latest_assess and score < 65.0:
                    t.skill_name = assessed_skill
                    t.title = f"Day {t.day_number} Remedial Lab: {assessed_skill}"
                    t.description = (
                        f"Re-allocated due to {score}% score in {assessed_skill}. "
                        f"Drill weak concepts: {', '.join(weak_concepts[:3]) or 'core fundamentals'}."
                    )
                    t.adapted_reason = f"Adjusted after {score}% assessment in {assessed_skill}"
                    adapted_count += 1
                elif latest_assess and score >= 80.0 and t.task_type == "practice":
                    t.task_type = "mini_project"
                    t.title = f"Day {t.day_number} Accelerated Build: {t.skill_name}"
                    t.description = f"Promoted to hands-on build after scoring {score}% in {assessed_skill}."
                    t.adapted_reason = f"Accelerated after {score}% mastery"
                    adapted_count += 1

        sprint.recalibrated_count = (sprint.recalibrated_count or 0) + 1
        sprint.execution_state = "replanned"
        sprint.checkpoint_summary = (
            f"Recalibrated #{sprint.recalibrated_count}: adjusted {adapted_count} pending task(s) "
            + (f"based on {assessed_skill} score ({score}%)." if latest_assess else "based on current progress.")
        )
        hist = list(sprint.progress_history or [])
        hist.append({"event": "replanned", "adapted_tasks": adapted_count, "at": datetime.now(timezone.utc).isoformat()})
        sprint.progress_history = hist[-25:]
        await db.commit()
        await db.refresh(sprint)

        await self.log_execution(
            db, user_id, f"sprint-recal-{sprint.id}",
            "Recalibrate learning sprint from assessment performance",
            "SUCCESS", t0, f"Assess score: {score}%", f"Adapted {adapted_count} tasks",
        )
        return self._serialize(sprint, tasks)

    @staticmethod
    def _serialize(sprint: LearningSprint, tasks: List[LearningSprintTask]) -> Dict[str, Any]:
        completed = sum(1 for t in tasks if t.is_completed)
        pct = round(completed / len(tasks) * 100.0, 1) if tasks else 0.0
        return {
            "id": sprint.id,
            "title": sprint.title,
            "target_role": sprint.target_role,
            "duration_days": sprint.duration_days,
            "focus_skills": sprint.focus_skills,
            "checkpoint_summary": sprint.checkpoint_summary,
            "recalibrated_count": sprint.recalibrated_count,
            "goal_prompt": getattr(sprint, "goal_prompt", "") or "",
            "execution_state": getattr(sprint, "execution_state", "active") or "active",
            "requires_approval": bool(getattr(sprint, "requires_approval", False)),
            "approved_by_user": bool(getattr(sprint, "approved_by_user", True)),
            "progress_history": getattr(sprint, "progress_history", []) or [],
            "deadline_at": sprint.deadline_at.isoformat() if getattr(sprint, "deadline_at", None) else None,
            "progress_percentage": pct,
            "completed_tasks": completed,
            "total_tasks": len(tasks),
            "created_at": sprint.created_at.isoformat(),
            "tasks": [
                {
                    "id": t.id,
                    "day_number": t.day_number,
                    "skill_name": t.skill_name,
                    "task_type": t.task_type,
                    "title": t.title,
                    "description": t.description,
                    "estimated_minutes": t.estimated_minutes,
                    "is_completed": t.is_completed,
                    "adapted_reason": t.adapted_reason,
                    "depends_on_task_id": getattr(t, "depends_on_task_id", None),
                    "checkpoint_gate": bool(getattr(t, "checkpoint_gate", False)),
                    "requires_approval": bool(getattr(t, "requires_approval", False)),
                    "approved_by_user": bool(getattr(t, "approved_by_user", True)),
                }
                for t in tasks
            ],
        }
