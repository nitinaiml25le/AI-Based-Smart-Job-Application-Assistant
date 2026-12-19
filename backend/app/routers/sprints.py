"""Autonomous Learning Sprint & Career Mission Planner router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import LearningSprint, LearningSprintTask, User
from app.schemas import (
    LearningSprintCreateRequest,
    MissionApprovalRequest,
    MissionCreateRequest,
    SprintTaskToggleRequest,
)
from app.security import get_current_user

router = APIRouter(prefix="/api/sprints", tags=["Learning Sprint & Mission Planner"])


@router.get("")
async def list_learning_sprints(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sprints = (
        await db.execute(
            select(LearningSprint)
            .where(LearningSprint.user_id == current_user.id)
            .order_by(LearningSprint.created_at.desc())
            .limit(10)
        )
    ).scalars().all()

    out = []
    for sp in sprints:
        tasks = (
            await db.execute(
                select(LearningSprintTask)
                .where(LearningSprintTask.sprint_id == sp.id)
                .order_by(LearningSprintTask.day_number.asc())
            )
        ).scalars().all()
        out.append(orchestrator.learning_planner_agent._serialize(sp, tasks))
    return {"sprints": out}


@router.post("")
async def create_learning_sprint(
    payload: LearningSprintCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.learning_planner_agent.create_sprint(
        user_id=current_user.id,
        target_role=payload.target_role,
        duration_days=payload.duration_days,
        db=db,
    )


@router.post("/{sprint_id}/recalibrate")
async def recalibrate_learning_sprint(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.learning_planner_agent.recalibrate_sprint(
            user_id=current_user.id,
            sprint_id=sprint_id,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/mission")
async def create_goal_mission(
    payload: MissionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.learning_planner_agent.create_mission_from_goal(
        user_id=current_user.id,
        goal_prompt=payload.goal_prompt,
        target_role=payload.target_role,
        duration_days=payload.duration_days,
        db=db,
    )


@router.post("/{sprint_id}/approve")
async def approve_mission_gate(
    sprint_id: int,
    payload: MissionApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.learning_planner_agent.approve_mission_gate(
            user_id=current_user.id,
            sprint_id=sprint_id,
            approved=payload.approved,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/tasks/{task_id}")
async def toggle_sprint_task(
    task_id: int,
    payload: SprintTaskToggleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.learning_planner_agent.toggle_task(
            user_id=current_user.id,
            task_id=task_id,
            is_completed=payload.is_completed,
            db=db,
        )
    except ValueError as exc:
        msg = str(exc)
        raise HTTPException(status_code=404 if "not found" in msg.lower() else 400, detail=msg)
