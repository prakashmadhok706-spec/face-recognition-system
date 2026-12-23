"""Centralized Pydantic request schemas for CoopSync AI."""

from typing import Optional

from pydantic import BaseModel


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LoginRequest(BaseModel):
    email_or_id: str
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "admin"  # admin | trainer only
    student_id: Optional[str] = None
    roll_number: Optional[str] = None
    department: Optional[str] = "Cooperative Administration"
    semester: Optional[str] = "Staff"
    degree: Optional[str] = "M.Tech"
    gender: Optional[str] = "Male"
    skills: Optional[str] = ""


class FaceRecognizeRequest(BaseModel):
    image_base64: str
    additional_frames: Optional[tuple[str, str]] = None
    liveness_token: Optional[str] = None
    student_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None
    session_id: Optional[str] = None
    device_info: Optional[str] = None


class QRVerifyRequest(BaseModel):
    qr_text: str
    student_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None
    timestamp: Optional[int] = None
    session_id: Optional[str] = None
    device_info: Optional[str] = None


class InstitutionConfigUpdate(BaseModel):
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    allowed_radius_meters: Optional[float] = None
    max_accuracy_threshold: Optional[float] = None
    enforce_geofence: Optional[bool] = None
    requester_role: Optional[str] = "admin"


class ChatRequest(BaseModel):
    query: str
    user_id: Optional[int] = None


class CreateCourseRequest(BaseModel):
    title: str
    category: str
    trainer_name: str
    duration: str
    description: str
    youtube_url: Optional[str] = None
    thumbnail: Optional[str] = None


class ModuleProgressUpdateRequest(BaseModel):
    is_completed: bool = True
    time_spent_minutes: Optional[int] = 10
    score: Optional[float] = None


class RevokeCertificateRequest(BaseModel):
    reason: Optional[str] = "Administrative revocation"


class JobApplyRequest(BaseModel):
    job_id: int
    user_id: int
    note: Optional[str] = "I am excited to apply for this role with my skill set in AI & ERP."


class JobCreateUpdateRequest(BaseModel):
    title: str
    company: str
    location: Optional[str] = "New Delhi (Hybrid)"
    type: Optional[str] = "Full-time"
    salary: Optional[str] = "Negotiable"
    required_skills: str
    description: Optional[str] = ""
    openings: Optional[int] = 1
    deadline: Optional[str] = "2027-12-31"
    status: Optional[str] = "Open"
    min_attendance_pct: Optional[float] = 0.0
    logo: Optional[str] = "https://images.unsplash.com/photo-1549923746-c502d488b3ea?w=100"


class ApplicationStatusUpdateRequest(BaseModel):
    status: str
    note: Optional[str] = None


class OfflineSyncItem(BaseModel):
    student_id: str
    student_name: str
    date: str
    time: str
    method: str
    confidence: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None


class OfflineSyncRequest(BaseModel):
    records: list[OfflineSyncItem]


class AddStudentRequest(BaseModel):
    id: str
    name: str
    roll: Optional[str] = ""
    gender: Optional[str] = "Male"
    dept: Optional[str] = "Computer Science & Engineering"
    year: Optional[str] = "3rd Year"
    course: Optional[str] = "B.Tech"
    sem: Optional[str] = "Sem 5"
    skills: Optional[str] = "Python, OpenCV, Machine Learning"
    email: Optional[str] = None
    password: Optional[str] = "pass123"


class CaptureSampleRequest(BaseModel):
    student_id: str
    student_name: str
    image_base64: str
    requester_role: Optional[str] = "admin"
    requester_id: Optional[str] = None
    target_samples: Optional[int] = 50


class UpdateStudentRequest(BaseModel):
    name: Optional[str] = None
    roll: Optional[str] = None
    gender: Optional[str] = None
    dept: Optional[str] = None
    year: Optional[str] = None
    course: Optional[str] = None
    sem: Optional[str] = None
    skills: Optional[str] = None
    email: Optional[str] = None


class VerifySkillRequest(BaseModel):
    skill_name: str
    level: Optional[str] = "Verified Proficient"
    evidence_ref: Optional[str] = "Faculty Evaluation"


class UpdateAttendanceRequest(BaseModel):
    status: Optional[str] = None
    method: Optional[str] = None
    time: Optional[str] = None
    date: Optional[str] = None


class ManualAttendanceRequest(BaseModel):
    student_id: str
    date: Optional[str] = None
    time: Optional[str] = None
    status: Optional[str] = "Present"
    method: Optional[str] = "Manual Override (Admin)"


class AIConfigRequest(BaseModel):
    provider: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None


class RecordInterventionRequest(BaseModel):
    student_id: str
    risk_level: Optional[str] = "Medium Risk"
    intervention_type: str = "Academic Counseling"
    title: str
    notes: Optional[str] = ""
    action_taken: Optional[str] = ""
    assigned_trainer_name: Optional[str] = "Faculty Mentor"
    follow_up_date: Optional[str] = None
    prediction_id: Optional[int] = None
    requester_role: Optional[str] = "trainer"


class UpdateInterventionRequest(BaseModel):
    status: Optional[str] = None
    action_taken: Optional[str] = None
    outcome_notes: Optional[str] = None
    follow_up_date: Optional[str] = None
    requester_role: Optional[str] = "trainer"


class PredictionFeedbackRequest(BaseModel):
    prediction_id: int
    user_id: int
    reviewer_name: str
    reviewer_role: Optional[str] = "trainer"
    actual_risk_status: str
    comments: Optional[str] = None


class AddAssessmentRequest(BaseModel):
    student_id: str
    subject: str
    assessment_type: str = "Quiz"
    score: float
    max_score: Optional[float] = 100.0
    weight: Optional[float] = 1.0
    date: Optional[str] = None


class RetrainModelRequest(BaseModel):
    model_type: Optional[str] = "RandomForestClassifier"
    requester_role: Optional[str] = "admin"
