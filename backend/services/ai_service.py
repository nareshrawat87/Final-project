import json
from backend.config import OPENAI_API_KEY  # Left for backwards compat if needed
from backend.prompts import (
    question_prompt_template, 
    post_10_question_prompt_template,
    evaluation_prompt_template, 
    role_suggestion_prompt_template,
    final_report_prompt_template
)
import random
import re
import time
from backend.services.gemini_service import LLMUnavailableError, generate_question, evaluate_answer as gemini_eval, generate_report as gemini_report, _call_gemini, analyze_role

ROLE_ANALYSIS_CACHE = {}

def get_role_analysis(job_role: str) -> dict:
    global ROLE_ANALYSIS_CACHE
    if job_role not in ROLE_ANALYSIS_CACHE:
        print(f"[ROLE ANALYZER] Dynamically extracting context for: {job_role}")
        try:
            analysis_text = analyze_role(job_role)
            content = analysis_text.replace("```json", "").replace("```", "").strip()
            ROLE_ANALYSIS_CACHE[job_role] = json.loads(content)
        except Exception as e:
            print(f"WARN: Failed to analyze role {job_role}: {e}")
            ROLE_ANALYSIS_CACHE[job_role] = {
                "domain": job_role,
                "core_skills": [f"{job_role} Problem Solving", f"{job_role} Coding", f"{job_role} System Design"],
                "tools": [f"{job_role} Frameworks", f"{job_role} Tooling"],
                "topics_for_interview": [f"{job_role} Architecture", f"{job_role} Debugging", f"{job_role} Best Practices"]
            }
    return ROLE_ANALYSIS_CACHE[job_role]

def generate_interview_question(job_role: str, experience_level: str, resume_context: str, previous_qa: str, current_q_num: int) -> str:
    # Difficulty Progression Logic
    level_instruction = ""
    exp = experience_level.lower()
    
    if current_q_num > 10:
        if "fresher" in exp or "beginner" in exp:
            level_instruction = "CRITICAL CONSTRAINT: You MUST provide ONLY HR (Behavioral) OR General Aptitude/Logical Reasoning questions. Mix them up. Do NOT ask any technical or coding questions."
        else:
            level_instruction = "CRITICAL CONSTRAINT: You MUST provide ONLY HR (Behavioral) and Leadership questions. Do NOT ask any technical or coding questions."
    else:
        if "fresher" in exp or "beginner" in exp:
            level_instruction = "CRITICAL DIFFICULTY CONSTRAINT: The candidate is a Fresher. You MUST provide ONLY Level 1 or Level 2 questions (Basic Fundamentals/Core Concepts). NEVER ask complex practical scenarios, system design, or advanced architecture questions."
        elif "mid" in exp or "intermediate" in exp:
            level_instruction = "CRITICAL DIFFICULTY CONSTRAINT: The candidate is Mid-Level. You MUST provide ONLY Level 3 or Level 4 questions (Medium Difficulty, Practical Application, Scenario-based). Avoid purely basic definitions."
        else:
            level_instruction = "CRITICAL DIFFICULTY CONSTRAINT: The candidate is Experienced (Senior). You MUST provide Level 4, Level 5, or Level 6 questions (Medium to Hard Difficulty, Advanced Scenarios, Debugging, Architecture/System Design). NEVER ask basic definitions."

    asked_questions = []
    if previous_qa:
        asked_questions = re.findall(r"Q\d+.*?: (.*?)(?=\n|$)", previous_qa)

    if current_q_num > 10:
        prompt_value = post_10_question_prompt_template.format(
            experience_level=experience_level,
            level_instruction=level_instruction,
            previous_qa=previous_qa or "No previous questions.",
            current_q_num=current_q_num
        )
    else:
        role_analysis = get_role_analysis(job_role)
        prompt_value = question_prompt_template.format(
            role_analysis_json=json.dumps(role_analysis),
            experience_level=experience_level,
            level_instruction=level_instruction,
            resume_context=resume_context or "No resume provided.",
            previous_qa=previous_qa or "No previous questions.",
            current_q_num=current_q_num
        )

    try:
        print("[LLM] Using Gemini")
        current_temp = 0.7
        current_prompt = prompt_value
        
        for attempt in range(3):
            # If retry, inject a strict anti-repetition line and bump temperature
            if attempt > 0:
                time.sleep(1.5) # Micro-delay to prevent bursting the Rate Limiter
                current_temp = min(1.0, current_temp + 0.15)
                # Ask the model explicitly to avoid the previous topics entirely
                current_prompt += f"\n\nCRITICAL: DO NOT ASK ABOUT: {' '.join(asked_questions[-2:])}"
            
            # Gemini generation using _call_gemini to control temperature
            q_text = _call_gemini(current_prompt, current_temp).strip()
            
            # Semantic Similarity Check / Memory Filter (Last 3 questions)
            q_words = set(re.findall(r'\b\w{5,}\b', q_text.lower()))
            duplicate = False
            for aq in asked_questions[-3:]:
                aq_words = set(re.findall(r'\b\w{5,}\b', aq.lower()))
                if len(q_words & aq_words) >= 3:
                    duplicate = True
                    break
                    
            if not duplicate:
                return q_text
            else:
                print(f"[INTERVIEW] Duplicate question regenerated (attempt {attempt+1})")
        
        raise LLMUnavailableError("Failed to generate unique question after 3 attempts.")
    except LLMUnavailableError:
        print("Gemini failed → using simulator")
        
        if current_q_num > 10:
            if "fresher" in exp or "beginner" in exp:
                pool = ["Tell me about a time you overcame a difficult challenge.", "Where do you see yourself in 5 years?", "If a train travels 60mph and...', what is the time to reach destination?", "How do you handle stressful situations?"]
                topic = random.choice(pool)
                return f"Q{current_q_num} (HR/Aptitude): {topic}"
            else:
                pool = ["Tell me about a time you disagreed with a manager.", "How do you handle team conflicts?", "Describe your leadership style.", "How do you prioritize tasks?"]
                topic = random.choice(pool)
                return f"Q{current_q_num} (HR): {topic}"

        difficulty = 1
        
        if previous_qa:
            scores = [float(s) for s in re.findall(r"Score: ([\d\.]+)/10", previous_qa)]
            if scores:
                last_score = scores[-1]
                if last_score >= 8.5: difficulty = min(6, len(scores) + 2)
                elif last_score >= 7.0: difficulty = min(6, len(scores) + 1)
                elif last_score <= 4.0: difficulty = max(1, len(scores) - 1)
                else: difficulty = min(6, len(scores))

        role_analysis = get_role_analysis(job_role)
        topics = role_analysis.get("topics_for_interview", ["General Technical Concepts"])
        tools = role_analysis.get("tools", ["Standard Tools"])
        core = role_analysis.get("core_skills", ["Problem Solving"])
        
        dynamic_pool = topics + tools + core
        asked_text = " ".join(asked_questions).lower()
        available_pool = [p for p in dynamic_pool if p.lower() not in asked_text]
        
        if not available_pool:
            available_pool = dynamic_pool # Fallback to original if we somehow exhausted all
            
        topic = random.choice(available_pool)
        
        question = f"Could you explain your experience with {topic} and how you would implement it in a real-world project?"
        
        # Ensure fallback doesn't repeat exact topic if we track it? Random chance is fine for fallback.
        labels = {1: "Fundamentals", 2: "Intermediate", 3: "Advanced", 4: "Scenario", 5: "Debugging", 6: "Architecture"}
        return f"Q{current_q_num} ({labels.get(difficulty, 'Technical')}): {question}"

def is_gibberish(answer: str) -> bool:
    if not answer or len(answer.strip()) < 15:
        return True
    
    words = answer.lower().split()
    unique_ratio = len(set(words)) / (len(words) + 1)

    # random letters / nonsense detection
    if unique_ratio > 0.9:
        return True
    
    vowels = sum(c in "aeiou" for c in answer.lower())
    if vowels / (len(answer) + 1) < 0.25:
        return True

    return False

def evaluate_answer(job_role: str, question: str, answer: str) -> dict:
    if is_gibberish(answer):
        return {
            "score": 0.0,
            "strengths": [],
            "weaknesses": ["No meaningful answer provided"],
            "improvements": ["Provide a clear and relevant answer"]
        }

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
        print("Gemini failed → using simulator")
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
        }

def generate_final_report(job_role: str, interview_history: str) -> str:
    prompt_value = final_report_prompt_template.format(
        job_role=job_role,
        interview_history=interview_history
    )
    
    try:
        print("[LLM] Using Gemini")
        generated_report = gemini_report(prompt_value)
    except LLMUnavailableError:
        print("Gemini failed → using simulator")
        scores = [float(s) for s in re.findall(r"Score: ([\d\.]+)/10", interview_history)]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        if avg_score >= 8.0:
            status = "STRONG HIRE"
            exec_summary = f"The candidate demonstrated a highly proactive and strong approach to technical challenges. Difficulty reached level {len(scores)//2 + 1} during the session. The candidate showed excellent depth and maturity in their responses."
        elif avg_score >= 7.0:
            status = "HIRE"
            exec_summary = f"The candidate demonstrated a good, competent approach to technical challenges. Difficulty reached level {len(scores)//2 + 1} during the session. They are well prepared for the role."
        elif avg_score >= 6.0:
            status = "POTENTIAL HIRE"
            exec_summary = f"The candidate showed an average but improving understanding of core concepts. There is clear potential, though further practice is needed on complex scenarios."
        elif avg_score >= 5.0:
            status = "MAYBE HIRE"
            exec_summary = f"The candidate has foundational awareness but needs more practice. Responses were average and lacked deep architectural insights."
        else:
            status = "NO HIRE"
            exec_summary = f"The candidate was unable to demonstrate meaningful technical depth during this session. At this stage, they are not ready for a technical role and need to focus on core fundamentals."

        mid_score_msg = "\nWork a little harder — you will be surely hired.\n" if 5.0 <= avg_score <= 7.0 else ""
        
        questions = re.findall(r"Q\d+.*?: (.*?)(?=\n|$)", interview_history)
        generated_report = f"""
# 📋 RECRUITER TECHNICAL EVALUATION REPORT
- **Role**: {job_role}
- **Composite Score**: {avg_score:.1f}/10
- **Hiring Recommendation**: {status}{mid_score_msg}

### 1️⃣ Executive Summary
{exec_summary}

### 2️⃣ Core Technical Strengths (Max 3)
{f"* No prominent strengths observed due to poor/gibberish answers" if avg_score < 2.0 else "* Technical Terminology Awareness\n* Communication Clarity in explanations\n* Structured approach to basic definitions"}

### 3️⃣ Identified Skill Gaps (Max 5)
* Limited mention of production trade-offs
* Need for more concrete real-world project examples
* Architectural "why" thinking needs refinement
* Debugging depth for complex systems
* Optimization strategy for large-scale data

### 4️⃣ Structured Learning Roadmap (Max 3)
* Focus on System Design and Production Trade-offs
* Build practical distributed scaling projects
* Understand the "High Level" view before diving into code

---
*Note: This report was generated using the Advanced Hiring Simulator.*
"""
    
    # Post-processing to deduplicate bullet lists
    # We will split text into sections based on markdown headers and clean bullet lists.
    # Note: A real implementation would parse the sections but here's a simpler robust deduplicator:
    lines = generated_report.split("\n")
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

    return "\n".join(cleaned_lines).strip()

def suggest_role_from_resume(resume_text: str) -> dict:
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
        content_text = response_text.strip()
        
        # Robust JSON extraction
        json_start = content_text.find("{")
        json_end = content_text.rfind("}")
        if json_start != -1 and json_end != -1:
            content_text = content_text[json_start:json_end+1]
            
        data = json.loads(content_text)
        return data
    except LLMUnavailableError as e:
        print(f"[ROLE SUGGESTION] Gemini Unavailable: {e}")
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
    except Exception as e:
        print(f"[ROLE SUGGESTION] Failed to parse: {e}")
        return {
            "suggested_role": "Software Developer",
            "explanation": "Defaulting to Software Developer."
        }
