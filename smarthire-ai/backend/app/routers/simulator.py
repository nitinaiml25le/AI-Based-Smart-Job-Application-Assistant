"""Career Twin & What-If Simulator router."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import CareerSimulation, User
from app.schemas import CareerSimulationRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/simulator", tags=["Career Twin Simulator"])


@router.get("/twin")
async def get_career_digital_twin(
    target_role: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.career_simulation_agent.get_digital_twin_state(
        user_id=current_user.id,
        db=db,
        target_role=target_role,
    )


@router.post("/twin/recalculate")
async def recalculate_career_digital_twin(
    target_role: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.career_simulation_agent.recalculate_twin(
        user_id=current_user.id,
        db=db,
        target_role=target_role,
        reason="User-requested twin state synchronization",
    )


@router.post("/run")
async def run_career_simulation(
    payload: CareerSimulationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.career_simulation_agent.simulate(
        user_id=current_user.id,
        scenario_name=payload.scenario_name,
        target_role=payload.target_role,
        horizon_days=payload.horizon_days,
        added_skills=payload.added_skills,
        added_projects_count=payload.added_projects_count,
        dsa_boost=payload.dsa_boost,
        alternative_roles=payload.alternative_roles,
        db=db,
        improved_assessment_score=payload.improved_assessment_score,
        new_target_role=payload.new_target_role,
    )


@router.get("/history")
async def list_simulations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(CareerSimulation)
            .where(CareerSimulation.user_id == current_user.id)
            .order_by(CareerSimulation.created_at.desc())
            .limit(15)
        )
    ).scalars().all()
    return {
        "simulations": [
            {
                "id": s.id,
                "scenario_name": s.scenario_name,
                "target_role": s.target_role,
                "horizon_days": s.horizon_days,
                "added_skills": s.added_skills,
                "added_projects_count": s.added_projects_count,
                "dsa_boost": s.dsa_boost,
                "baseline_readiness": s.baseline_readiness,
                "simulated_readiness": s.simulated_readiness,
                "baseline_role_match": s.baseline_role_match,
                "simulated_role_match": s.simulated_role_match,
                "estimated_effort_hours": s.estimated_effort_hours,
                "remaining_gaps": s.remaining_gaps,
                "learning_sequence": s.learning_sequence,
                "path_comparisons": s.path_comparisons,
                "disclaimer": s.disclaimer,
                "created_at": s.created_at.isoformat(),
            }
            for s in rows
        ]
    }
