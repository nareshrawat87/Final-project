import sys
import os
from unittest.mock import MagicMock

# Add project root to path
sys.path.append(os.getcwd())

from backend.services.ai_service import generate_interview_question, evaluate_answer, generate_final_report, suggest_role_from_resume

def test_question_phases():
    print("--- Testing Question Phases ---")
    role = "Backend Developer"
    level = "Senior"
    resume = "Experience with Python, FastAPI, PostgreSQL, and AWS."
    
    # Phase 1: Fundamentals
    q1 = generate_interview_question(role, level, resume, "", 1)
    print(f"Phase 1 (Q1): {q1}")
    
    # Phase 2: Practical (simulating 6 questions in history)
    history_p2 = "Question: Q1\nAnswer: A1\n" * 6
    q7 = generate_interview_question(role, level, resume, history_p2, 7)
    print(f"Phase 2 (Q7): {q7}")
    
    # Phase 3: Advanced (simulating 11 questions in history)
    history_p3 = "Question: Q1\nAnswer: A1\n" * 11
    q12 = generate_interview_question(role, level, resume, history_p3, 12)
    print(f"Phase 3 (Q12): {q12}")
    
    # Phase 4: Architecture (simulating 16 questions in history)
    history_p4 = "Question: Q1\nAnswer: A1\n" * 16
    q17 = generate_interview_question(role, level, resume, history_p4, 17)
    print(f"Phase 4 (Q17): {q17}")

def test_evaluation_rubric():
    print("\n--- Testing Evaluation Rubric ---")
    role = "Frontend Developer"
    question = "How do you optimize React performance for large lists?"
    
    # Strong answer
    good_answer = "I use React Window or React Virtualized to only render visible rows. I also ensure components are memoized with React.memo and use useMemo/useCallback to prevent unnecessary re-renders."
    eval_good = evaluate_answer(role, question, good_answer)
    print(f"Good Answer Score: {eval_good.get('score')}")
    print(f"Strengths: {eval_good.get('strengths')}")
    
    # Weak/Irrelevant answer
    bad_answer = "I like React because it's fast and I use it every day for my projects."
    eval_bad = evaluate_answer(role, question, bad_answer)
    print(f"Bad Answer Score: {eval_bad.get('score')}")
    print(f"Weaknesses: {eval_bad.get('weaknesses')}")

def test_final_report():
    print("\n--- Testing Final Report ---")
    role = "DevOps Engineer"
    history = "Question: Explain CI/CD.\nAnswer: I use Jenkins and GitHub Actions.\nScore: 8/10\n\n"
    report = generate_final_report(role, history)
    print(f"Final Report Sample:\n{report[:200]}...")

def test_role_suggestion():
    print("\n--- Testing Role Suggestion ---")
    resume_text = "Expert React developer with 5 years experience in building UI components and managing state with Redux."
    suggestion = suggest_role_from_resume(resume_text)
    print(f"Suggested Role: {suggestion.get('suggested_role')}")
    print(f"Explanation: {suggestion.get('explanation')}")

if __name__ == "__main__":
    test_question_phases()
    test_evaluation_rubric()
    test_final_report()
    test_role_suggestion()
