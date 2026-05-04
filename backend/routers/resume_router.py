from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User, ResumeData
from backend.auth import get_current_user
from backend.services.resume_service import extract_text_from_pdf

router = APIRouter(prefix="/api/resume", tags=["Resume"])

@router.post("/upload")
def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
    content = file.file.read()
    parsed_text = extract_text_from_pdf(content)
    
    if not parsed_text:
        raise HTTPException(status_code=400, detail="Could not extract text from PDF")
        
    resume = ResumeData(
        user_id=current_user.id,
        parsed_text=parsed_text
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    
    return {"message": "Resume uploaded successfully", "resume_id": resume.id, "parsed_text": parsed_text}
