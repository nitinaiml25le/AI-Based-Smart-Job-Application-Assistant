from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class ProjectItem(BaseModel):
    title: str
    description: str
    tech_stack: List[str] = []


class ProfileUpdate(BaseModel):
    college: Optional[str] = ""
    degree: Optional[str] = ""
    branch: Optional[str] = ""
    semester: Optional[str] = ""
    cgpa: Optional[float] = None
    programming_languages: List[str] = []
    technical_skills: List[str] = []
    soft_skills: List[str] = []
    projects: List[ProjectItem] = []
    certifications: List[str] = []
    career_interests: List[str] = []
    preferred_locations: List[str] = []
    preferred_roles: List[str] = []
    experience_level: Optional[str] = "Fresher"


class JobSearchQuery(BaseModel):
    keywords: str = "Software Engineer"
    location: str = ""
    job_type: str = ""


class ApplicationCreate(BaseModel):
    job_id: Optional[int] = None
    company_name: str
    job_title: str
    apply_url: str = ""
    status: str = "Saved"
    deadline: Optional[datetime] = None
    notes: str = ""


class ApplicationStatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = None


class InterviewGenerateRequest(BaseModel):
    job_id: Optional[int] = None
    role_title: str = "Software Developer"
    job_description: str = ""


class InterviewAnswerSubmit(BaseModel):
    question_id: int
    user_answer: str = Field(..., min_length=5)
    speech_metrics: Dict[str, Any] = Field(default_factory=dict)


class AutonomousWorkflowRequest(BaseModel):
    workflow_type: str
    query: str = ""
    job_id: Optional[int] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    job_id: Optional[int] = None


# --- Next-Gen Feature Schemas ---
class EvidenceLinkRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)
    github_url: str = Field(..., min_length=8, max_length=500)
    note: str = ""


class ChallengeGenerateRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)


class ChallengeSubmitRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)
    submission_text: str = Field(..., min_length=15, max_length=6000)


class JobTrustRequest(BaseModel):
    job_id: Optional[int] = None
    title: str = ""
    company: str = ""
    location: str = ""
    salary_range: str = ""
    apply_url: str = ""
    description: str = ""


class AssessmentStartRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)
    domain: str = "Programming"  # Programming | Databases | AI/ML | Communication | General
    initial_difficulty: str = "Beginner"


class AssessmentSubmitRequest(BaseModel):
    session_id: int
    question_index: int
    submission_text: str = Field(..., min_length=5, max_length=6000)


class CareerSimulationRequest(BaseModel):
    scenario_name: str = Field("Custom Career Scenario", max_length=200)
    target_role: str = Field(..., min_length=2, max_length=200)
    horizon_days: int = Field(30, ge=7, le=180)
    added_skills: List[str] = Field(default_factory=list)
    added_projects_count: int = Field(0, ge=0, le=10)
    dsa_boost: bool = False
    improved_assessment_score: Optional[float] = Field(None, ge=0, le=100)
    new_target_role: Optional[str] = None
    alternative_roles: List[str] = Field(default_factory=list)


class RecruiterSimulateRequest(BaseModel):
    resume_id: Optional[int] = None
    job_id: Optional[int] = None
    target_role: str = ""


class HiringSimulateRequest(BaseModel):
    job_id: Optional[int] = None
    resume_id: Optional[int] = None
    target_role: str = ""


class InterviewFollowUpRequest(BaseModel):
    question_id: int
    previous_answer: str = Field(..., min_length=5, max_length=5000)


class LearningSprintCreateRequest(BaseModel):
    target_role: str = Field("AI / Machine Learning Engineer", min_length=2, max_length=200)
    duration_days: int = 7  # 7 | 30 | 90 | custom


class MissionCreateRequest(BaseModel):
    goal_prompt: str = Field(..., min_length=5, max_length=500)
    target_role: str = ""
    duration_days: Optional[int] = Field(None, ge=7, le=180)


class MissionApprovalRequest(BaseModel):
    approved: bool = True


class SprintTaskToggleRequest(BaseModel):
    is_completed: bool


class ArenaStartRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)
    track_type: str = "python_code"  # python_code | sql_query | java_rubric | dsa | ai_ml | debugging | project
    initial_difficulty: str = "Beginner"


class ArenaSubmitRequest(BaseModel):
    session_id: int
    question_index: int
    submission_text: str = Field(..., min_length=5, max_length=8000)


class OutcomeEventCreate(BaseModel):
    application_id: Optional[int] = None
    event_type: str = Field(..., min_length=2, max_length=60)
    resume_id: Optional[int] = None
    notes: str = Field("", max_length=1000)

