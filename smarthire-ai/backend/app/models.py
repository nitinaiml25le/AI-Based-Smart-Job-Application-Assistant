from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    profile = relationship("StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    college = Column(String(255), default="")
    degree = Column(String(120), default="")
    branch = Column(String(120), default="")
    semester = Column(String(50), default="")
    cgpa = Column(Float, nullable=True)
    programming_languages = Column(JSON, default=list)
    soft_skills = Column(JSON, default=list)
    projects = Column(JSON, default=list)
    certifications = Column(JSON, default=list)
    career_interests = Column(JSON, default=list)
    preferred_locations = Column(JSON, default=list)
    preferred_roles = Column(JSON, default=list)
    experience_level = Column(String(50), default="Fresher")
    ai_career_summary = Column(Text, default="")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profile")


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(100), nullable=False)
    category = Column(String(50), default="Technical")
    proficiency = Column(String(50), default="Intermediate")
    verified_from_resume = Column(Boolean, default=False)

    __table_args__ = (Index("ix_user_skill_name", "user_id", "name"),)


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    raw_text = Column(Text, default="")
    parsed_data = Column(JSON, default=dict)
    ats_score = Column(Float, default=0.0)
    analysis_feedback = Column(JSON, default=dict)
    improved_suggestions = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(255), unique=True, index=True, nullable=False)
    title = Column(String(255), index=True, nullable=False)
    company = Column(String(255), index=True, nullable=False)
    location = Column(String(255), default="Remote")
    job_type = Column(String(80), default="Full-time")
    experience_required = Column(String(80), default="0-1 Years")
    salary_range = Column(String(120), default="Not Disclosed")
    description = Column(Text, nullable=False)
    apply_url = Column(String(1024), nullable=False)
    source_provider = Column(String(80), default="DemoDataset")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    requirements = relationship("JobRequirement", back_populates="job", uselist=False, cascade="all, delete-orphan")


class JobRequirement(Base):
    __tablename__ = "job_requirements"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    required_skills = Column(JSON, default=list)
    preferred_skills = Column(JSON, default=list)
    tools_frameworks = Column(JSON, default=list)
    keywords = Column(JSON, default=list)
    responsibilities = Column(JSON, default=list)
    simplified_summary = Column(Text, default="")

    job = relationship("Job", back_populates="requirements")


class JobMatch(Base):
    __tablename__ = "job_matches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=False)
    compatibility_score = Column(Float, default=0.0)
    skills_score = Column(Float, default=0.0)
    education_score = Column(Float, default=0.0)
    experience_score = Column(Float, default=0.0)
    location_score = Column(Float, default=0.0)
    matching_skills = Column(JSON, default=list)
    partial_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    explanation = Column(Text, default="")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (Index("ix_user_job_match", "user_id", "job_id", unique=True),)


class SkillGapReport(Base):
    __tablename__ = "skill_gap_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True)
    target_role = Column(String(255), default="")
    possessed_skills = Column(JSON, default=list)
    improving_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    roadmap_steps = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    company_name = Column(String(255), nullable=False)
    job_title = Column(String(255), nullable=False)
    apply_url = Column(String(1024), default="")
    status = Column(String(50), default="Saved")
    applied_date = Column(DateTime(timezone=True), nullable=True)
    deadline = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, default="")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    round_name = Column(String(120), default="Technical Mock Interview")
    scheduled_at = Column(DateTime(timezone=True), default=utcnow)
    overall_score = Column(Float, nullable=True)
    feedback_summary = Column(Text, default="")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(50), default="AI_INSIGHT")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), index=True, nullable=False)
    question_type = Column(String(50), default="Technical")
    question_text = Column(Text, nullable=False)
    model_answer = Column(Text, default="")
    key_concepts = Column(JSON, default=list)
    difficulty = Column(String(30), default="Medium")
    parent_question_id = Column(Integer, nullable=True)
    is_follow_up = Column(Boolean, default=False)


class InterviewResponse(Base):
    __tablename__ = "interview_responses"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    user_answer = Column(Text, nullable=False)
    score = Column(Float, default=0.0)
    strengths = Column(JSON, default=list)
    weak_areas = Column(JSON, default=list)
    improvement_feedback = Column(Text, default="")
    communication_score = Column(Float, default=0.0)
    relevance_score = Column(Float, default=0.0)
    difficulty_at_attempt = Column(String(30), default="Medium")
    improved_example = Column(Text, default="")
    speech_metrics = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class CareerRoadmap(Base):
    __tablename__ = "career_roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    target_role = Column(String(255), nullable=False)
    readiness_score = Column(Float, default=0.0)
    readiness_breakdown = Column(JSON, default=dict)
    plan_30_days = Column(JSON, default=list)
    plan_60_days = Column(JSON, default=list)
    plan_90_days = Column(JSON, default=list)
    weekly_actions = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AIAgentExecutionLog(Base):
    __tablename__ = "ai_agent_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    workflow_id = Column(String(64), index=True, nullable=False)
    agent_name = Column(String(100), nullable=False)
    action = Column(String(255), nullable=False)
    status = Column(String(40), default="SUCCESS")
    latency_ms = Column(Integer, default=0)
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 1: Skill Evidence Intelligence Graph ---
class SkillEvidence(Base):
    __tablename__ = "skill_evidences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    skill_name = Column(String(100), index=True, nullable=False)
    verification_status = Column(String(30), default="claimed")  # claimed | documented | tested | verified
    confidence_score = Column(Float, default=15.0)               # 0 - 100
    evidence_sources = Column(JSON, default=list)                # [{type, title, url, snippet, added_at}]
    github_links = Column(JSON, default=list)
    uploaded_docs = Column(JSON, default=list)                   # [{filename, path, summary, uploaded_at}]
    practical_challenge = Column(JSON, default=dict)             # {prompt, criteria, completed, submission_score}
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (Index("ix_user_skill_evidence", "user_id", "skill_name", unique=True),)


class SkillEvidenceHistory(Base):
    __tablename__ = "skill_evidence_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    skill_name = Column(String(100), nullable=False)
    status_snapshot = Column(String(30), nullable=False)
    confidence_score = Column(Float, default=0.0)
    note = Column(String(255), default="")
    recorded_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 2: Intelligent Job Trust and Risk Analyzer ---
class JobTrustReport(Base):
    __tablename__ = "job_trust_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    company = Column(String(255), default="")
    apply_url = Column(String(1024), default="")
    trust_score = Column(Float, default=75.0)                    # 0 - 100 (higher = safer/more transparent)
    risk_level = Column(String(30), default="Low")               # Low | Moderate | Elevated
    confidence_level = Column(String(30), default="Medium")      # Low | Medium | High
    risk_indicators = Column(JSON, default=list)                 # [{code, label, severity, reason, evidence}]
    evidence_used = Column(JSON, default=list)
    precautions = Column(JSON, default=list)
    disclaimer = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 3: Adaptive Skill Verification Lab ---
class SkillAssessmentSession(Base):
    __tablename__ = "skill_assessment_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    skill_name = Column(String(100), nullable=False)
    domain = Column(String(60), default="Programming")           # Programming | Databases | AI/ML | Communication | General
    current_difficulty = Column(String(30), default="Beginner")  # Beginner | Intermediate | Advanced
    questions_asked = Column(JSON, default=list)                 # [{q_index, difficulty, prompt, kind, expected_concepts, rubric}]
    overall_score = Column(Float, default=0.0)
    status = Column(String(30), default="in_progress")           # in_progress | completed
    weak_concepts = Column(JSON, default=list)
    improvement_tasks = Column(JSON, default=list)
    track_type = Column(String(40), default="conceptual")  # conceptual | python_code | sql_query | java_rubric | dsa | debugging | project
    test_cases = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SkillAssessmentAttempt(Base):
    __tablename__ = "skill_assessment_attempts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("skill_assessment_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    question_index = Column(Integer, nullable=False)
    difficulty = Column(String(30), nullable=False)
    question_prompt = Column(Text, nullable=False)
    submission_text = Column(Text, nullable=False)
    score = Column(Float, default=0.0)
    feedback = Column(Text, default="")
    weak_concepts = Column(JSON, default=list)
    next_difficulty = Column(String(30), default="Intermediate")
    execution_result = Column(JSON, default=dict)
    passed_tests = Column(Integer, default=0)
    total_tests = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 4: Career Twin & What-If Simulator ---
class CareerSimulation(Base):
    __tablename__ = "career_simulations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    scenario_name = Column(String(200), nullable=False)
    target_role = Column(String(200), nullable=False)
    horizon_days = Column(Integer, default=30)
    added_skills = Column(JSON, default=list)
    added_projects_count = Column(Integer, default=0)
    dsa_boost = Column(Boolean, default=False)
    baseline_readiness = Column(Float, default=0.0)
    simulated_readiness = Column(Float, default=0.0)
    baseline_role_match = Column(Float, default=0.0)
    simulated_role_match = Column(Float, default=0.0)
    estimated_effort_hours = Column(Integer, default=40)
    remaining_gaps = Column(JSON, default=list)
    learning_sequence = Column(JSON, default=list)
    path_comparisons = Column(JSON, default=list)
    disclaimer = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 5: Recruiter Perspective Simulator ---
class ResumePerspectiveAudit(Base):
    __tablename__ = "resume_perspective_audits"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    target_role = Column(String(200), default="")
    overall_clarity = Column(Float, default=0.0)
    perspectives = Column(JSON, default=dict)                    # {ats, technical_recruiter, hiring_manager, job_fit}
    missing_evidence = Column(JSON, default=list)
    bullet_rewrites = Column(JSON, default=list)
    integrity_notice = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 7: Job Market Intelligence Radar ---
class MarketSnapshot(Base):
    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    jobs_analyzed = Column(Integer, default=0)
    top_skills = Column(JSON, default=list)                      # [{skill, count, pct}]
    emerging_skills = Column(JSON, default=list)
    company_comparisons = Column(JSON, default=list)
    role_trends = Column(JSON, default=list)
    recommendations = Column(JSON, default=list)
    data_sources = Column(JSON, default=list)
    limitations = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- FEATURE 8: Autonomous Learning Sprint Planner ---
class LearningSprint(Base):
    __tablename__ = "learning_sprints"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    target_role = Column(String(200), nullable=False)
    duration_days = Column(Integer, default=7)                   # 7 | 30 | 90 | custom e.g. 45
    focus_skills = Column(JSON, default=list)
    checkpoint_summary = Column(Text, default="")
    recalibrated_count = Column(Integer, default=0)
    goal_prompt = Column(Text, default="")
    execution_state = Column(String(30), default="active")       # active | awaiting_approval | completed | replanned
    requires_approval = Column(Boolean, default=False)
    approved_by_user = Column(Boolean, default=True)
    progress_history = Column(JSON, default=list)
    deadline_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class LearningSprintTask(Base):
    __tablename__ = "learning_sprint_tasks"

    id = Column(Integer, primary_key=True, index=True)
    sprint_id = Column(Integer, ForeignKey("learning_sprints.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    day_number = Column(Integer, default=1)
    skill_name = Column(String(100), default="General")
    task_type = Column(String(40), default="practice")           # practice | mini_project | checkpoint | reassessment
    title = Column(String(255), nullable=False)
    description = Column(Text, default="")
    estimated_minutes = Column(Integer, default=45)
    is_completed = Column(Boolean, default=False)
    adapted_reason = Column(String(255), default="")
    depends_on_task_id = Column(Integer, nullable=True)
    checkpoint_gate = Column(Boolean, default=False)
    requires_approval = Column(Boolean, default=False)
    approved_by_user = Column(Boolean, default=True)


# --- v3.0 INNOVATION A: Personal Career Digital Twin ---
class CareerTwinSnapshot(Base):
    __tablename__ = "career_twin_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    target_role = Column(String(200), default="")
    readiness_score = Column(Float, default=0.0)
    verified_skill_score = Column(Float, default=0.0)
    claimed_count = Column(Integer, default=0)
    documented_count = Column(Integer, default=0)
    tested_count = Column(Integer, default=0)
    verified_count = Column(Integer, default=0)
    interview_avg = Column(Float, default=0.0)
    sprint_progress = Column(Float, default=0.0)
    application_stats = Column(JSON, default=dict)
    missing_evidence_warnings = Column(JSON, default=list)
    recommended_actions = Column(JSON, default=list)
    formula_breakdown = Column(JSON, default=dict)
    recorded_at = Column(DateTime(timezone=True), default=utcnow)


# --- v3.0 INNOVATION D: Explainable Hiring Decision Simulator ---
class HiringDecisionReport(Base):
    __tablename__ = "hiring_decision_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    target_role = Column(String(200), default="")
    overall_alignment = Column(Float, default=0.0)
    satisfied_requirements = Column(JSON, default=list)
    partially_satisfied = Column(JSON, default=list)
    missing_requirements = Column(JSON, default=list)
    unverified_claims = Column(JSON, default=list)
    evidence_quality = Column(JSON, default=dict)
    preparation_recommendations = Column(JSON, default=list)
    resume_improvements = Column(JSON, default=list)
    disclaimer = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- v3.0 INNOVATION E: Expanded Opportunity Discovery ---
class Opportunity(Base):
    __tablename__ = "opportunities"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(180), unique=True, index=True, nullable=False)
    category = Column(String(80), index=True, nullable=False)  # Internship | Graduate Trainee | Hackathon | Research | Open Source | Competition | Scholarship | Training
    title = Column(String(255), nullable=False)
    organization = Column(String(200), nullable=False)
    location = Column(String(180), default="Remote / Online")
    eligibility = Column(String(255), default="College Students / Freshers")
    deadline = Column(String(80), default="Rolling")
    required_skills = Column(JSON, default=list)
    quality_indicators = Column(JSON, default=list)
    description = Column(Text, default="")
    source_url = Column(String(1024), default="")
    source_provider = Column(String(120), default="SmartHire Curated Catalog")
    last_verified_at = Column(String(40), default="2026-12-13")
    is_curated = Column(Boolean, default=True)


# --- v3.0 INNOVATION G: Personal Career Outcome Learning Loop ---
class CareerOutcomeEvent(Base):
    __tablename__ = "career_outcome_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="SET NULL"), nullable=True)
    event_type = Column(String(60), nullable=False)  # submitted | recruiter_response | assessment_invite | interview_invite | offer_selected | rejected
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, default="")
    snapshot_readiness = Column(Float, default=0.0)
    snapshot_verified_score = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utcnow)


# --- v3.0 SECURITY & SENSITIVE ACTION AUDIT LOG ---
class SecurityAuditLog(Base):
    __tablename__ = "security_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    action = Column(String(120), nullable=False)
    resource = Column(String(120), default="")
    status = Column(String(30), default="SUCCESS")
    detail = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

