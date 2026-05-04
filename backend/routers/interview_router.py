from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from backend.database import get_db
from backend.models import User, Interview, Question, Answer, Feedback, ResumeData
from backend.schemas import InterviewStart, InterviewResponse, QuestionResponse, AnswerResponse
from backend.auth import get_current_user
from backend.services.ai_service import generate_interview_question, evaluate_answer, generate_final_report
from backend.services.video_service import detect_face_in_frame, transcribe_audio
import json

router = APIRouter(prefix="/api/interview", tags=["Interview"])

@router.post("/start", response_model=InterviewResponse)
def start_interview(req: InterviewStart, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interview = Interview(
        user_id=current_user.id,
        job_role=req.job_role,
        experience_level=req.experience_level,
        interview_type=req.interview_type,
        status="started"
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview

@router.post("/{interview_id}/generate-question", response_model=QuestionResponse)
def generate_question_endpoint(
    interview_id: int, 
    is_continue: bool = False,
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    questions = db.query(Question).filter(Question.interview_id == interview.id).order_by(Question.order.asc()).all()
    previous_qa = ""
    for q in questions:
        ans = db.query(Answer).filter(Answer.question_id == q.id).first()
        # Even if answer is missing, we include the question to help AI context
        # and to ensure current_q_num is correct.
        ans_text = ans.transcript if ans else "[Pending Answer]"
        previous_qa += f"Question: {q.content}\nAnswer: {ans_text}\n"
            
    if len(questions) == 10 and not is_continue:
        print(f"🛑 [STRICT STOP] Interview {interview_id} paused at 10 questions. Awaiting explicit continue.")
        raise HTTPException(status_code=400, detail="Interview paused at 10 questions. Explicit continuation required.")
        
    if len(questions) >= 20:
        raise HTTPException(status_code=400, detail="Interview limit of 20 questions reached.")

    print(f"DEBUG: Generating Q{len(questions)+1} for role {interview.job_role}")
    print(f"DEBUG: History length: {len(previous_qa)}")
            
    resume = db.query(ResumeData).filter(ResumeData.user_id == current_user.id).first()
    resume_context = resume.parsed_text if resume else ""
    
    question_text = generate_interview_question(
        job_role=interview.job_role,
        experience_level=interview.experience_level,
        resume_context=resume_context,
        previous_qa=previous_qa,
        current_q_num=len(questions) + 1
    )
    
    if question_text == "INTERVIEW_COMPLETE":
        raise HTTPException(status_code=400, detail="Interview completed successfully. Please check your feedback.")
    
    new_q = Question(
        interview_id=interview.id,
        content=question_text,
        order=len(questions) + 1
    )
    db.add(new_q)
    db.commit()
    db.refresh(new_q)
    return new_q


@router.post("/{interview_id}/answer/{question_id}", response_model=AnswerResponse)
def submit_answer(
    interview_id: int,
    question_id: int,
    answer_text: Optional[str] = Form(None),
    video_file: Optional[UploadFile] = File(None),
    audio_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    question = db.query(Question).filter(Question.id == question_id, Question.interview_id == interview_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
        
    transcript = answer_text or ""
    transcription_status = "SUCCESS" if transcript else "PENDING"
    face_detected = True
    
    if not video_file and not audio_file and not answer_text:
        transcription_status = "FAILED"
        transcript = "Audio not captured properly"
    elif video_file:
        video_bytes = video_file.file.read()
        result = transcribe_audio(video_bytes)
        if isinstance(result, dict):
            transcript = result.get("text", "")
            transcription_status = result.get("status", "FAILED")
        else:
            transcript = result
            transcription_status = "SUCCESS" if result and "failed" not in result.lower() else "FAILED"
        face_detected = detect_face_in_frame(video_bytes)
    elif audio_file:
        audio_bytes = audio_file.file.read()
        result = transcribe_audio(audio_bytes)
        if isinstance(result, dict):
            transcript = result.get("text", "")
            transcription_status = result.get("status", "FAILED")
        else:
            transcript = result
            transcription_status = "SUCCESS" if result and "failed" not in result.lower() else "FAILED"
            
    if transcription_status == "SUCCESS":
        evaluation = evaluate_answer(
            job_role=question.interview.job_role,
            question=question.content,
            answer=transcript
        )
    else:
        evaluation = None
        
    ai_score = evaluation.get("score", 0.0) if evaluation else 0.0
    ai_feedback = json.dumps(evaluation) if evaluation else None
    
    answer = Answer(
        question_id=question.id,
        transcript=transcript,
        ai_score=ai_score,
        ai_feedback=ai_feedback,
        face_detected=face_detected,
        transcription_status=transcription_status
    )
    db.add(answer)
    db.commit()
    db.refresh(answer)
    return answer

@router.post("/test-transcription")
def test_transcription(
    video_file: Optional[UploadFile] = File(None),
    audio_file: Optional[UploadFile] = File(None),
    current_user: User = Depends(get_current_user)
):
    if not video_file and not audio_file:
        return {"status": "FAILED", "text": "No audio/video file provided"}
        
    file_bytes = video_file.file.read() if video_file else audio_file.file.read()
    result = transcribe_audio(file_bytes)
    
    if isinstance(result, str):
        return {"status": "SUCCESS" if "failed" not in result.lower() else "FAILED", "text": result}
    
    return result

@router.post("/{interview_id}/end")
def end_interview(interview_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    interview.status = "report_generated"
    
    interview_history = ""
    total_score = 0
    ans_count = 0
    overall_strengths = ""
    overall_weaknesses = ""
    overall_tips = ""
    
    questions = db.query(Question).filter(Question.interview_id == interview.id).all()

    for q in questions:
        ans = db.query(Answer).filter(Answer.question_id == q.id).first()
        if ans:
            total_score += ans.ai_score or 0
            ans_count += 1
            interview_history += f"Question: {q.content}\nAnswer: {ans.transcript}\nScore: {ans.ai_score}/10\n\n"
            if ans.ai_feedback:
                try:
                    fb = json.loads(ans.ai_feedback)
                    overall_strengths += "- " + ", ".join(fb.get("strengths", [])) + "\n"
                    overall_weaknesses += "- " + ", ".join(fb.get("weaknesses", [])) + "\n"
                    overall_tips += "- " + ", ".join(fb.get("improvements", [])) + "\n"
                except Exception:
                    pass
            
    try:
        final_report_text = generate_final_report(interview.job_role, interview_history)
    except Exception as e:
        print(f"ERROR in generate_final_report: {e}")
        final_report_text = "Standard evaluation completed. See individual question scores below."
    
    interview.total_score = (total_score / ans_count) if ans_count > 0 else 0
    
    feedback = Feedback(
        interview_id=interview.id,
        overall_strengths=overall_strengths,
        overall_weaknesses=overall_weaknesses,
        improvement_tips=overall_tips,
        overall_report=final_report_text
    )
    db.add(feedback)
    db.commit()
    
    print(f"DEBUG: Interview {interview_id} ended successfully.")
    
    return {"message": "Interview ended", "total_score": interview.total_score, "final_report": final_report_text}

@router.post("/{interview_id}/submit")
def submit_interview(interview_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    interview.status = "completed"
    db.commit()
    return {"message": "Interview officially submitted", "status": interview.status}

@router.delete("/{interview_id}")
def delete_interview(interview_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    db.delete(interview)
    db.commit()
    return {"message": "Interview deleted successfully"}

@router.get("/history")
def get_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interviews = db.query(Interview).filter(Interview.user_id == current_user.id).order_by(Interview.created_at.desc()).all()
    return interviews

@router.get("/{interview_id}")
def get_interview(interview_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    interview = db.query(Interview).filter(Interview.id == interview_id, Interview.user_id == current_user.id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    questions = db.query(Question).filter(Question.interview_id == interview.id).order_by(Question.order.asc()).all()
    q_and_a = []
    for q in questions:
        ans = db.query(Answer).filter(Answer.question_id == q.id).first()
        q_and_a.append({
            "question": q,
            "answer": ans
        })
        
    feedback = db.query(Feedback).filter(Feedback.interview_id == interview.id).first()
    
    return {
        "interview": interview,
        "q_and_a": q_and_a,
        "feedback": feedback
    }
