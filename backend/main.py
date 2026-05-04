from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.database import engine, Base
from backend.routers import auth_router, interview_router, resume_router, ai_router

def run_migrations():
    import sqlite3
    import os
    db_path = "ai_interview.db"
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(answers)")
            columns = [col[1] for col in cursor.fetchall()]
            if "transcription_status" not in columns:
                cursor.execute("ALTER TABLE answers ADD COLUMN transcription_status VARCHAR(20) DEFAULT 'SUCCESS'")
                conn.commit()
            conn.close()
            print("Database migration for transcription_status successful.")
        except Exception as e:
            print(f"Migration error: {e}")

# Create database tables
Base.metadata.create_all(bind=engine)
run_migrations()

app = FastAPI(title="AI Interview Assistant API")

# Setup CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(interview_router.router)
app.include_router(resume_router.router)
app.include_router(ai_router.router)

@app.get("/")
def health_check():
    return {"status": "ok", "message": "AI Interview Assistant Backend is running"}
