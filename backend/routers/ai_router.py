from fastapi import APIRouter, Depends, Body, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User, Interview, ResumeData, Question, Answer
from backend.services.ai_service import generate_interview_question, evaluate_answer, suggest_role_from_resume
from backend.auth import get_current_user
from backend.schemas import QuestionResponse

router = APIRouter(prefix="/api/ai", tags=["AI"])

@router.post("/generate-question")
def ai_generate_question(
    interview_id: int = Body(None, description="Provide this to auto-fetch context"),
    job_role: str = Body(None),
    experience_level: str = Body(None),
    resume_context: str = Body(""),
    previous_qa: str = Body(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if interview_id:
        interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
        if not interview:
            raise HTTPException(status_code=404, detail="Interview not found")
            
        job_role = interview.job_role
        experience_level = interview.experience_level
        
        resume = db.query(ResumeData).filter(ResumeData.user_id == current_user.id).order_by(ResumeData.uploaded_at.desc()).first()
        resume_context = resume.parsed_text if resume else ""
        
        # Get previous questions and answers
        previous_qa = ""
        questions = db.query(Question).filter(Question.interview_id == interview.id).order_by(Question.order.asc()).all()
        for q in questions:
            ans = db.query(Answer).filter(Answer.question_id == q.id).first()
            ans_text = ans.transcript if ans and ans.transcript else "No answer"
            previous_qa += f"Q: {q.content}\nA: {ans_text}\n\n"
            
        order = len(questions) + 1
        question_text = generate_interview_question(job_role, experience_level, resume_context, previous_qa, order)
        
        question = Question(interview_id=interview.id, content=question_text, order=order)
        db.add(question)
        db.commit()
        db.refresh(question)
        return {"question": question_text, "question_id": question.id}

    question_text = generate_interview_question(job_role or "General", experience_level or "Unknown", resume_context, previous_qa, 1)
    return {"question": question_text}

@router.post("/evaluate-answer")
def ai_evaluate_answer(
    job_role: str = Body(...),
    question: str = Body(...),
    answer: str = Body(...),
    current_user: User = Depends(get_current_user)
):
    evaluation = evaluate_answer(job_role, question, answer)
    return evaluation

@router.post("/suggest-role-from-resume")
def ai_suggest_role(
    resume_text: str = Body(..., embed=True),
    current_user: User = Depends(get_current_user)
):
    suggestion = suggest_role_from_resume(resume_text)
    return suggestion
