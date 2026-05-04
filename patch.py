import sys
import re

file_path = r"c:\Users\Lenovo\OneDrive\Desktop\Ai virtual assistant\backend\services\ai_service.py"

with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Top of file replacements
content = content.replace("from langchain_openai import ChatOpenAI\nfrom backend.config import OPENAI_API_KEY", "from backend.config import OPENAI_API_KEY  # Left for backwards compat if needed")

llm_init_target = """try:
    if not OPENAI_API_KEY or "your_api_key" in str(OPENAI_API_KEY).lower():
        llm = None
    else:
        llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.7, openai_api_key=OPENAI_API_KEY)
except Exception:
    llm = None"""

content = content.replace(llm_init_target, """from backend.services.gemini_service import LLMUnavailableError, generate_question, evaluate_answer as gemini_eval, generate_report as gemini_report, _call_gemini""")


# 2. generate_interview_question
old_generate_q = r"def generate_interview_question.*?return response.content.strip()"
new_generate_q = """def generate_interview_question(job_role: str, experience_level: str, resume_context: str, previous_qa: str, current_q_num: int) -> str:
    # Difficulty Progression Logic
    level_instruction = ""
    if current_q_num <= 2:
        level_instruction = "CRITICAL CONSTRAINT: You MUST provide a Level 1 or Level 2 question (Fundamentals)."
    elif current_q_num <= 6:
        level_instruction = "CRITICAL CONSTRAINT: You MUST provide a Level 2, Level 3, or Level 4 question."
    elif current_q_num <= 8:
        level_instruction = "CRITICAL CONSTRAINT: You MUST provide a Level 3, Level 4, or Level 5 question."
    else:
        level_instruction = "CRITICAL CONSTRAINT: You MUST provide a Level 5 or Level 6 question (Debugging/Architecture)."

    asked_questions = []
    if previous_qa:
        asked_questions = re.findall(r"Q\d+.*?: (.*?)(?=\n|$)", previous_qa)

    prompt_value = question_prompt_template.format(
        job_role=job_role,
        experience_level=experience_level,
        resume_context=resume_context or "No resume provided.",
        previous_qa=previous_qa or "No previous questions.",
        current_q_num=current_q_num
    ) + "\\n\\n" + level_instruction

    try:
        print("[LLM] Using Gemini")
        for attempt in range(3):
            # Gemini generation
            q_text = generate_question(prompt_value).strip()
            
            # Semantic Similarity Check / Memory Filter
            q_words = set(re.findall(r'\\b\\w{5,}\\b', q_text.lower()))
            duplicate = False
            for aq in asked_questions:
                aq_words = set(re.findall(r'\\b\\w{5,}\\b', aq.lower()))
                if len(q_words & aq_words) >= 3:
                    duplicate = True
                    break
                    
            if not duplicate:
                return q_text
            else:
                print(f"[INTERVIEW] Duplicate question regenerated (attempt {attempt+1})")
        
        raise LLMUnavailableError("Failed to generate unique question after 3 attempts.")
    except LLMUnavailableError:
        print("[LLM] Falling back to Simulator")
        difficulty = 1
        
        if previous_qa:
            scores = [float(s) for s in re.findall(r"Score: ([\\d\\.]+)/10", previous_qa)]
            if scores:
                last_score = scores[-1]
                if last_score >= 8.5: difficulty = min(6, len(scores) + 2)
                elif last_score >= 7.0: difficulty = min(6, len(scores) + 1)
                elif last_score <= 4.0: difficulty = max(1, len(scores) - 1)
                else: difficulty = min(6, len(scores))

        pool_role = next((r for r in SIMULATED_ADAPTIVE_POOL.keys() if r.lower() in job_role.lower()), "Java Developer")
        role_pool = SIMULATED_ADAPTIVE_POOL.get(pool_role)
        
        level_questions = role_pool.get(difficulty, role_pool[1])
        available = [q for q in level_questions if q not in asked_questions]
        
        if not available:
            available = [q for q in role_pool[max(1, difficulty-1)] if q not in asked_questions]
        
        question = random.choice(available) if available else "Explain a complex technical challenge you solved recently."
        labels = {1: "Fundamentals", 2: "Intermediate", 3: "Advanced", 4: "Scenario", 5: "Debugging", 6: "Architecture"}
        return f"Q{current_q_num} ({labels.get(difficulty, 'Technical')}): {question}" """

content = re.sub(old_generate_q, new_generate_q.replace('\\', '\\\\'), content, flags=re.DOTALL)


# 3. evaluate_answer
old_evaluate_ans = r"def evaluate_answer.*?return data.*?except Exception:.*?return {.*?}"
new_evaluate_ans = """def evaluate_answer(job_role: str, question: str, answer: str) -> dict:
    if answer == "Answer not captured":
        return {
            "score": 0.0,
            "strengths": [],
            "weaknesses": ["Answer not captured"],
            "improvements": ["Ensure your microphone is working and speak clearly to provide an answer."],
            "ideal_answer": "No answer provided to evaluate."
        }
        
    if answer == "Audio captured but transcription failed":
        return {
            "score": 0.0,
            "strengths": [],
            "weaknesses": ["Audio captured but transcription failed"],
            "improvements": ["Try adjusting your microphone sensitivity or reducing background noise."],
            "ideal_answer": "No transcript available to provide an ideal technical comparison."
        }

    prompt_value = evaluation_prompt_template.format(
        job_role=job_role,
        question=question, 
        answer=answer
    )
    
    try:
        print("[LLM] Using Gemini")
        response_text = gemini_eval(prompt_value)
        content_text = response_text.replace("```json", "").replace("```", "").strip()
        data = json.loads(content_text)
        return data
    except LLMUnavailableError:
        print("[LLM] Falling back to Simulator")
        answer = answer.strip()
        word_count = len(answer.split())
        
        has_tradeoffs = any(w in answer.lower() for w in ["trade-off", "alternative", "however", "depends", "whereas", "pros and cons"])
        has_examples = any(w in answer.lower() for w in ["for example", "instance", "scenario", "in my experience", "used"])
        has_tools = any(w in answer.lower() for w in ["framework", "library", "tool", "postgresql", "docker", "react", "spring", "aws"])
        
        depth = min(2.5, word_count / 20)
        accuracy = 2.5 if word_count > 15 else 1.0
        clarity = 2.0 if word_count > 10 else 0.5
        maturity = (1.5 if has_tradeoffs else 0) + (1.5 if has_examples else 0)
        
        total_score = round(depth + accuracy + clarity + maturity + random.uniform(-0.5, 0.5), 1)
        score = max(0.0, min(10.0, total_score))
        
        topic = "the requested technical domain"
        
        if score >= 8.5:
            strengths = [f"Strong technical maturity; addressed {topic} with trade-offs.", "Demonstrated real-world implementation experience."]
            weaknesses = ["Could further detail low-level optimization metrics."]
            improvements = ["Focus on articulating specific system-level bottlenecks mentioned in architectural best practices."]
        elif score >= 6.0:
            strengths = [f"Solid understanding of {topic} basics.", "Good communication clarity."]
            weaknesses = ["Limited mention of trade-offs or alternative tools.", "Needs more practical examples."]
            improvements = ["Try to frame your answers using the 'Situation-Action-Result' method with technical tools."]
        else:
            strengths = ["Attempted basic definition.", "Familiar with core terminology."]
            weaknesses = ["Lacks technical depth and accuracy.", "Did not identify key architectural constraints."]
            improvements = ["Review foundational documentation and practice explaining the 'why' behind implementation choices."]

        return {
            "score": score,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "improvements": improvements
        }
    except Exception:
        return {
            "score": 5.0,
            "strengths": ["Answer received."],
            "weaknesses": ["Could not parse detailed AI evaluation."],
            "improvements": ["Try to be more specific in your next answer."],
            "ideal_answer": "Refer to standard industry practices for this specific question."
        }"""

content = re.sub(old_evaluate_ans, new_evaluate_ans.replace('\\', '\\\\'), content, flags=re.DOTALL)


# 4. generate_final_report
old_final_report = r"def generate_final_report.*?return response.content.strip()"
new_final_report = """def generate_final_report(job_role: str, interview_history: str) -> str:
    prompt_value = final_report_prompt_template.format(
        job_role=job_role,
        interview_history=interview_history
    )
    
    try:
        print("[LLM] Using Gemini")
        generated_report = gemini_report(prompt_value)
    except LLMUnavailableError:
        print("[LLM] Falling back to Simulator")
        scores = [float(s) for s in re.findall(r"Score: ([\\d\\.]+)/10", interview_history)]
        avg_score = sum(scores) / len(scores) if scores else 0
        status = "Strong Hire" if avg_score >= 8.5 else "Hire" if avg_score >= 7.0 else "Borderline" if avg_score >= 5.0 else "No Hire"
        
        questions = re.findall(r"Q\\d+.*?: (.*?)(?=\\n|$)", interview_history)
        expert_section = "\\n".join([f"- **Q**: {q}\\n  **Expert Answer**: [Simulated] A strong candidate would define {q[:20]}... using trade-offs like scalability vs latency and tools like Redis or Docker." for q in questions])

        generated_report = f\"\"\"
# 📋 RECRUITER TECHNICAL EVALUATION REPORT (Simulated)
- **Role**: {job_role}
- **Composite Score**: {avg_score:.1f}/10
- **Hiring Recommendation**: {status.upper()}

### 1️⃣ Executive Summary
The candidate demonstrated a {"proactive" if avg_score > 7 else "basic"} approach to technical challenges. Difficulty reached level {len(scores)//2 + 1} during the session.

### 2️⃣ Core Technical Strengths (Min 5)
* Technical Terminology Awareness
* Communication Clarity in explanations
* Structured approach to basic definitions
* Awareness of high-level architectural concepts
* Potential for rapid growth in a structured environment

### 3️⃣ Identified Skill Gaps
* Limited mention of production trade-offs
* Need for more concrete real-world project examples
* Architectural "why" thinking needs refinement
* Debugging depth for complex systems
* Optimization strategy for large-scale data

### 4️⃣ Question-by-Question Expert Answers
{expert_section}

### 5️⃣ Structured Learning Roadmap
- **Critical Topics**: System Design, Production Trade-offs, Latency Optimization
- **Practical Tasks**: Build a distributed caching layer; Implement CI/CD for a monolith.
- **Career Growth Advice**: Focus on the "High Level" view before diving into implementation.

---
*Note: This report was generated using the Advanced Hiring Simulator.*
\"\"\"
    
    # Post-processing to deduplicate bullet lists
    # We will split text into sections based on markdown headers and clean bullet lists.
    # Note: A real implementation would parse the sections but here's a simpler robust deduplicator:
    lines = generated_report.split("\\n")
    cleaned_lines = []
    
    current_section = ""
    seen_bullets_strengths = []
    seen_bullets_gaps = []
    seen_bullets_roadmap = []

    for line in lines:
        is_bullet = line.strip().startswith(("*", "-")) and "**Q**" not in line and "**Practical Tasks**" not in line and "**Career Growth Advice**" not in line and "**Critical Topics**" not in line
        lower_line = line.strip().lower()
        
        if "### 2️⃣" in line or "Technical Strengths" in line:
            current_section = "strengths"
            cleaned_lines.append(line)
            continue
        elif "### 3️⃣" in line or "Skill Gaps" in line:
            current_section = "gaps"
            cleaned_lines.append(line)
            continue
        elif "### 5️⃣" in line or "Learning Roadmap" in line:
            current_section = "roadmap"
            cleaned_lines.append(line)
            continue
        elif line.startswith("###") or line.startswith("---") or line.startswith("# "):
            current_section = ""

        if is_bullet and current_section == "strengths":
            if lower_line not in seen_bullets_strengths and len(seen_bullets_strengths) < 5:
                seen_bullets_strengths.append(lower_line)
                cleaned_lines.append(line)
            continue
        elif is_bullet and current_section == "gaps":
            if lower_line not in seen_bullets_gaps and len(seen_bullets_gaps) < 5:
                seen_bullets_gaps.append(lower_line)
                cleaned_lines.append(line)
            continue
        elif is_bullet and current_section == "roadmap":
            if lower_line not in seen_bullets_roadmap and len(seen_bullets_roadmap) < 5:
                # only applies to pure bullets in roadmap if any, otherwise roadmap format is tracked separately
                seen_bullets_roadmap.append(lower_line)
                cleaned_lines.append(line)
            continue
            
        cleaned_lines.append(line)

    return "\\n".join(cleaned_lines).strip() """

content = re.sub(old_final_report, new_final_report.replace('\\', '\\\\'), content, flags=re.DOTALL)


# 5. suggest_role_from_resume
old_suggest = r"def suggest_role_from_resume.*?return data.*?except Exception:.*?return {.*?}"
new_suggest = """def suggest_role_from_resume(resume_text: str) -> dict:
    predefined_roles = [
        "Python Developer", "Java Developer", "Web Developer", "Frontend Developer", 
        "Backend Developer", "Full Stack Developer", "Data Scientist", "Data Analyst", 
        "Database Administrator", "UI/UX Designer", "DevOps Engineer", "Cloud Engineer", 
        "Cyber Security Analyst", "Mobile App Developer", "Machine Learning Engineer", 
        "AI/ML Engineer", "Software Developer"
    ]

    prompt_value = role_suggestion_prompt_template.format(
        resume_text=resume_text,
        predefined_roles=", ".join(predefined_roles)
    )
    
    try:
        response_text = _call_gemini(prompt_value, 0.2)
        content_text = response_text.replace("```json", "").replace("```", "").strip()
        data = json.loads(content_text)
        return data
    except LLMUnavailableError:
        text_lower = resume_text.lower()
        if "data scientist" in text_lower or "machine learning" in text_lower: role = "Data Scientist"
        elif "data analyst" in text_lower or "tableau" in text_lower: role = "Data Analyst"
        elif "java" in text_lower: role = "Java Developer"
        elif "python" in text_lower: role = "Python Developer"
        elif "react" in text_lower or "frontend" in text_lower: role = "Frontend Developer"
        elif "node" in text_lower or "backend" in text_lower: role = "Backend Developer"
        elif "devops" in text_lower or "docker" in text_lower: role = "DevOps Engineer"
        elif "aws" in text_lower or "cloud" in text_lower: role = "Cloud Engineer"
        elif "android" in text_lower or "ios" in text_lower: role = "Mobile App Developer"
        else: role = "Software Developer"
            
        return {
            "suggested_role": role,
            "explanation": f"Based on keyword detection, you seem aligned with {role}."
        }
    except Exception:
        return {
            "suggested_role": "Full Stack Developer",
            "explanation": "Defaulting to Full Stack Developer."
        }"""
        
content = re.sub(old_suggest, new_suggest.replace('\\', '\\\\'), content, flags=re.DOTALL)


content = content.replace("\\\\n", "\\n")
content = content.replace("\\\\b", "\\b")
content = content.replace("\\\\w", "\\w")
content = content.replace("\\\\d", "\\d")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Patching complete.")
