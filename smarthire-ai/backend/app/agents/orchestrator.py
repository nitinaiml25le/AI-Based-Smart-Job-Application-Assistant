import uuid
from typing import Any, Dict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.adaptive_assessment_agent import AdaptiveAssessmentAgent
from app.agents.application_agent import ApplicationManagementAgent
from app.agents.career_advisor_agent import CareerAdvisorAgent
from app.agents.career_agent import CareerProfileAgent
from app.agents.career_simulation_agent import CareerSimulationAgent
from app.agents.interview_agent import AIInterviewPrepAgent
from app.agents.job_analysis_agent import JobDescriptionAnalysisAgent
from app.agents.job_search_agent import IntelligentJobSearchAgent
from app.agents.job_trust_agent import JobTrustAnalysisAgent
from app.agents.learning_planner_agent import AdaptiveLearningPlannerAgent
from app.agents.market_intel_agent import MarketIntelligenceAgent
from app.agents.opportunity_agent import OpportunityDiscoveryAgent
from app.agents.outcome_learning_agent import CareerOutcomeLearningAgent
from app.agents.recruiter_eval_agent import RecruiterEvaluationAgent
from app.agents.resume_agent import ResumeIntelligenceAgent
from app.agents.skill_evidence_agent import SkillEvidenceVerificationAgent
from app.agents.skill_matching_agent import AISkillMatchingAgent
from app.models import Job


class CentralAgentOrchestrator:
    def __init__(self):
        # Existing 8 agents
        self.career_agent = CareerProfileAgent()
        self.job_search_agent = IntelligentJobSearchAgent()
        self.job_analysis_agent = JobDescriptionAnalysisAgent()
        self.skill_matching_agent = AISkillMatchingAgent()
        self.resume_agent = ResumeIntelligenceAgent()
        self.interview_agent = AIInterviewPrepAgent()
        self.application_agent = ApplicationManagementAgent()
        self.career_advisor_agent = CareerAdvisorAgent()

        # Next-generation specialized agents
        self.skill_evidence_agent = SkillEvidenceVerificationAgent()
        self.job_trust_agent = JobTrustAnalysisAgent()
        self.adaptive_assessment_agent = AdaptiveAssessmentAgent()
        self.career_simulation_agent = CareerSimulationAgent()
        self.recruiter_eval_agent = RecruiterEvaluationAgent()
        self.market_intel_agent = MarketIntelligenceAgent()
        self.learning_planner_agent = AdaptiveLearningPlannerAgent()

        # v3.0 Autonomous Career Intelligence agents
        self.opportunity_agent = OpportunityDiscoveryAgent()
        self.outcome_learning_agent = CareerOutcomeLearningAgent()

    async def execute_autonomous_workflow(
        self,
        workflow_type: str,
        user_id: int,
        db: AsyncSession,
        params: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        workflow_id = f"wf-{uuid.uuid4().hex[:10]}"
        params = params or {}
        context: Dict[str, Any] = {"user_id": user_id, "workflow_id": workflow_id, **params}

        if workflow_type == "discover_and_match":
            profile = await self.career_agent.run(context, db)
            context["profile"] = profile
            search_out = await self.job_search_agent.run(context, db)
            context["jobs"] = search_out["jobs"]
            analysis_out = await self.job_analysis_agent.run(context, db)
            context["analyzed_jobs"] = analysis_out["analyzed_jobs"]
            match_out = await self.skill_matching_agent.run(context, db)

            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": [
                    "CareerProfileAgent",
                    "IntelligentJobSearchAgent",
                    "JobDescriptionAnalysisAgent",
                    "AISkillMatchingAgent",
                ],
                "provider": search_out["provider"],
                "profile_summary": profile["summary"],
                "matches": match_out["ranked_matches"],
            }

        if workflow_type == "interview_prep_pipeline":
            job_id = params.get("job_id")
            job = None
            if job_id:
                job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()

            role_title = job.title if job else (params.get("query") or "Software & AI Engineer")
            jd = job.description if job else params.get("query", "Python, SQL, REST APIs, Problem Solving")

            if job:
                await self.job_analysis_agent.analyze_job(job, user_id, workflow_id, db)

            session_data = await self.interview_agent.create_session(
                user_id=user_id,
                role_title=role_title,
                job_description=jd,
                job_id=job.id if job else None,
                workflow_id=workflow_id,
                db=db,
            )
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": ["JobDescriptionAnalysisAgent", "AIInterviewPrepAgent"],
                **session_data,
            }

        if workflow_type == "career_roadmap":
            profile = await self.career_agent.run(context, db)
            app_audit = await self.application_agent.run(context, db)
            advisor_out = await self.career_advisor_agent.run(context, db)
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": [
                    "CareerProfileAgent",
                    "ApplicationManagementAgent",
                    "CareerAdvisorAgent",
                ],
                "profile": profile,
                "applications_summary": app_audit,
                **advisor_out,
            }

        if workflow_type == "full_employability_suite":
            profile = await self.career_agent.run(context, db)
            evidence_graph = await self.skill_evidence_agent.sync_and_build_graph(user_id, workflow_id, db)
            market_radar = await self.market_intel_agent.analyze_market(user_id, db)
            target_role = params.get("query") or (profile.get("preferred_roles") or ["AI / Software Engineer"])[0]
            sprint = await self.learning_planner_agent.create_sprint(user_id, target_role, 7, db)
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": [
                    "CareerProfileAgent",
                    "SkillEvidenceVerificationAgent",
                    "MarketIntelligenceAgent",
                    "AdaptiveLearningPlannerAgent",
                ],
                "evidence_summary": evidence_graph["summary"],
                "market_jobs_analyzed": market_radar["jobs_analyzed"],
                "sprint_id": sprint["id"],
            }

        if workflow_type == "career_mission_pipeline":
            goal = params.get("query") or "Prepare me for a Python Developer Internship in 45 days."
            twin = await self.career_simulation_agent.recalculate_twin(user_id, db, reason="Pre-mission Digital Twin sync")
            mission = await self.learning_planner_agent.create_mission_from_goal(
                user_id=user_id, goal_prompt=goal, target_role="", duration_days=None, db=db
            )
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": ["CareerSimulationAgent", "AdaptiveLearningPlannerAgent"],
                "digital_twin_readiness": twin["readiness_score"],
                "mission": mission,
            }

        if workflow_type == "hiring_decision_pipeline":
            report = await self.recruiter_eval_agent.simulate_hiring_decision(
                user_id=user_id,
                job_id=params.get("job_id"),
                resume_id=params.get("resume_id"),
                target_role=params.get("query") or "",
                db=db,
            )
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": ["RecruiterEvaluationAgent"],
                "hiring_report": report,
            }

        if workflow_type == "full_v3_intelligence_sync":
            twin = await self.career_simulation_agent.recalculate_twin(user_id, db, reason="Unified v3.0 command center sync")
            opps = await self.opportunity_agent.discover(user_id, "", params.get("query") or "", db)
            outcomes = await self.outcome_learning_agent.analyze_outcomes(user_id, db)
            return {
                "workflow_id": workflow_id,
                "workflow_type": workflow_type,
                "agents_executed": ["CareerSimulationAgent", "OpportunityDiscoveryAgent", "CareerOutcomeLearningAgent"],
                "digital_twin": twin,
                "opportunities_count": len(opps["opportunities"]),
                "outcomes_summary": outcomes["summary"],
            }

        raise ValueError(f"Unsupported workflow_type: {workflow_type}")


orchestrator = CentralAgentOrchestrator()
