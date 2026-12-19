from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def _ensure_column(conn, table: str, column: str, col_def: str) -> None:
    res = await conn.execute(text(f"PRAGMA table_info({table})"))
    existing = {row[1] for row in res.fetchall()}
    if column not in existing:
        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}"))


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # v2.0 safe additive migrations
        await _ensure_column(conn, "interview_questions", "difficulty", "VARCHAR(30) DEFAULT 'Medium'")
        await _ensure_column(conn, "interview_questions", "parent_question_id", "INTEGER")
        await _ensure_column(conn, "interview_questions", "is_follow_up", "BOOLEAN DEFAULT 0")
        await _ensure_column(conn, "interview_responses", "communication_score", "FLOAT DEFAULT 0.0")
        await _ensure_column(conn, "interview_responses", "relevance_score", "FLOAT DEFAULT 0.0")
        await _ensure_column(conn, "interview_responses", "difficulty_at_attempt", "VARCHAR(30) DEFAULT 'Medium'")
        # v3.0 safe additive migrations
        await _ensure_column(conn, "interview_responses", "improved_example", "TEXT DEFAULT ''")
        await _ensure_column(conn, "interview_responses", "speech_metrics", "JSON DEFAULT '{}'")
        await _ensure_column(conn, "skill_assessment_sessions", "track_type", "VARCHAR(40) DEFAULT 'conceptual'")
        await _ensure_column(conn, "skill_assessment_sessions", "test_cases", "JSON DEFAULT '[]'")
        await _ensure_column(conn, "skill_assessment_attempts", "execution_result", "JSON DEFAULT '{}'")
        await _ensure_column(conn, "skill_assessment_attempts", "passed_tests", "INTEGER DEFAULT 0")
        await _ensure_column(conn, "skill_assessment_attempts", "total_tests", "INTEGER DEFAULT 0")
        await _ensure_column(conn, "learning_sprints", "goal_prompt", "TEXT DEFAULT ''")
        await _ensure_column(conn, "learning_sprints", "execution_state", "VARCHAR(30) DEFAULT 'active'")
        await _ensure_column(conn, "learning_sprints", "requires_approval", "BOOLEAN DEFAULT 0")
        await _ensure_column(conn, "learning_sprints", "approved_by_user", "BOOLEAN DEFAULT 1")
        await _ensure_column(conn, "learning_sprints", "progress_history", "JSON DEFAULT '[]'")
        await _ensure_column(conn, "learning_sprints", "deadline_at", "DATETIME")
        await _ensure_column(conn, "learning_sprint_tasks", "depends_on_task_id", "INTEGER")
        await _ensure_column(conn, "learning_sprint_tasks", "checkpoint_gate", "BOOLEAN DEFAULT 0")
        await _ensure_column(conn, "learning_sprint_tasks", "requires_approval", "BOOLEAN DEFAULT 0")
        await _ensure_column(conn, "learning_sprint_tasks", "approved_by_user", "BOOLEAN DEFAULT 1")
