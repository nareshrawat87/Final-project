from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    mobile_number: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    mobile_number: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class InterviewStart(BaseModel):
    job_role: str
    experience_level: str
    interview_type: str

class InterviewResponse(BaseModel):
    id: int
    user_id: int
    job_role: str
    experience_level: str
    interview_type: str
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True
        
class QuestionResponse(BaseModel):
    id: int
    interview_id: int
    content: str
    order: int
    
    class Config:
        from_attributes = True

class AnswerResponse(BaseModel):
    id: int
    question_id: int
    ai_score: Optional[float]
    ai_feedback: Optional[str]
    
    class Config:
        from_attributes = True
