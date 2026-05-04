from langchain_core.prompts import PromptTemplate

# PART 1 - QUESTION GENERATION PROMPT
question_prompt_template = PromptTemplate(
    input_variables=["role_analysis_json", "experience_level", "level_instruction", "resume_context", "previous_qa", "current_q_num"],
    template="""You are an ADVANCED AI TECHNICAL INTERVIEW ENGINE generating technical questions.

Generate ONE question using this role analysis:
{role_analysis_json}

CANDIDATE EXPERIENCE LEVEL: {experience_level}
{level_instruction}

ADAPTIVE DIFFICULTY LADDER (LEVELS 1-6):
Level 1: Basic Fundamentals
Level 2: Intermediate Core Concepts
Level 3: Advanced Concepts
Level 4: Practical Scenario / Application
Level 5: Deep Debugging / Troubleshooting
Level 6: Architecture / System Design

ADAPTIVE RULES:
- Performance HISTORY: {previous_qa}
- Current Question Number: {current_q_num}
- Adjust your difficulty based on the candidate's history, BUT ALWAYS STAY WITHIN THE BOUNDS OF THEIR EXPERIENCE LEVEL ({experience_level}).

HARD CONSTRAINTS:
1. Question MUST be based on extracted topics in the role analysis.
2. Do NOT generate generic software questions.
3. NEVER ASK CROSS-ROLE QUESTIONS: Strictly stay within the exact domain of the role.
4. NO HR QUESTIONS: Never ask generic HR questions like "Tell me about yourself".
5. ANTI-REPETITION: Avoid repeating previous questions or similar concepts.

FINAL OUTPUT RULE:
Return ONLY the question text. 
No numbering, no level labels, no explanations. Just the question.
"""
)

# PART 1.5 - POST-10 QUESTION GENERATION PROMPT (HR / APTITUDE)
post_10_question_prompt_template = PromptTemplate(
    input_variables=["experience_level", "level_instruction", "previous_qa", "current_q_num"],
    template="""You are an ADVANCED AI INTERVIEW ENGINE. The technical portion of the interview has concluded.

CANDIDATE EXPERIENCE LEVEL: {experience_level}
{level_instruction}

ADAPTIVE RULES:
- Performance HISTORY: {previous_qa}
- Current Question Number: {current_q_num}

HARD CONSTRAINTS:
1. STRICTLY NO TECHNICAL OR CODING QUESTIONS. Do not ask about frameworks, languages, or tools.
2. ANTI-REPETITION: Avoid repeating previous questions or similar concepts.
3. If aptitude/logical reasoning is requested, make it a verbal puzzle or standard logical reasoning question suitable for an interview format.

FINAL OUTPUT RULE:
Return ONLY the question text. 
No numbering, no explanations. Just the question.
"""
)

# PART 2 - ANSWER EVALUATION PROMPT
evaluation_prompt_template = PromptTemplate(
    input_variables=["job_role", "question", "answer"],
    template="""You are a SENIOR TECHNICAL INTERVIEWER evaluating an answer for: {job_role}.

Question: {question}
Candidate's Answer: {answer}

SCORING RUBRIC (0-10):
Evaluate based on:
1. Depth: Did the candidate explain the 'why' and 'how'?
2. Accuracy: Is the technical concept correct?
3. Clarity: Is the explanation understandable and professional?
4. Technical Maturity: Does it include trade-offs, real-world examples, or best practices?

SCORE DEFINITIONS:
0-2: No real answer or completely irrelevant.
3-4: Very shallow, common misconceptions.
5-6: Basic understanding, lacks detail or maturity.
7-8: Good understanding, includes implementation details.
9-10: Strong Hire-level answer with trade-offs and maturity.

CRITICAL RULES:
- SCORE VARIANCE: Every question must be scored uniquely. Do NOT give identical scores to all questions.
- GAP DETECTION: Detect REAL engineering gaps like "Weak architecture thinking", "Poor debugging approach".
- IDEAL ANSWERS: DO NOT generate or include the 'ideal_answer' here. Leave it for the final report.
- IRRELEVANT/GIBBERISH/EMPTY ANSWERS:
  If the answer is completely irrelevant, gibberish, empty, or unattempted, you MUST return exactly 0 score and clear arrays:
  {{
    "score": 0,
    "strengths": [],
    "weaknesses": ["No relevant answer provided."],
    "improvements": []
  }}
  Do not invent gaps or improvements for unattempted questions.

Provide evaluation in valid JSON format ONLY:
{{
  "score": <number 0-10>,
  "strengths": ["<Specific technical strength related to technical maturity or depth>"],
  "weaknesses": ["<Specific technical gap in thinking or concept>"],
  "improvements": ["<Actionable senior-level tip to improve this specific answer>"]
}}
"""
)

# PART 3 - FINAL REPORT PROMPT
final_report_prompt_template = PromptTemplate(
    input_variables=["job_role", "interview_history"],
    template="""You are a SENIOR TECHNICAL HIRING MANAGER.
Generate a SHORT, PROFESSIONAL RECRUITER-GRADE evaluation report for a {job_role} interview.
Reduce verbosity by 50%. Use short recruiter-style wording. No long paragraphs anywhere.

INTERVIEW HISTORY:
{interview_history}

REPORT SECTIONS & RULES:

1. COMPOSITE SCORE (0-10): Calculate average score from history.

2. MANDATORY HIRING DECISION SCALE (STRICT RULE):
You MUST assign the hiring recommendation EXACTLY based on the Composite Score using this scale:
- Score 0.0 to 4.9: NO HIRE
- Score 5.0 to 5.9: MAYBE HIRE
- Score 6.0 to 6.9: POTENTIAL HIRE
- Score 7.0 to 7.9: HIRE
- Score 8.0 to 10.0: STRONG HIRE

2.1. MID-SCORE MESSAGE:
If the Composite Score is between 5.0 and 7.0 (inclusive), you MUST add this exact line immediately below the Hiring Recommendation:
"Work a little harder — you will be surely hired."

### 1️⃣ Executive Summary
Create an adaptive executive summary. The tone MUST STRICTLY align with the Composite Score.
- Score 8.0 to 10.0 (Strong Hire): Strong performance tone. Praise technical depth and maturity. NO negative words like "not ready", "no knowledge", or "unable".
- Score 7.0 to 7.9 (Hire): Good performance tone. Competent and ready.
- Score 5.0 to 6.9 (Maybe/Potential Hire): Average but improving tone. Show promise but highlight need for more practice.
- Score 0.0 to 4.9 (No Hire): Improvement needed tone. Be polite but clear about lack of readiness.

🚨 MANDATORY RULE:
Executive summary MUST align with the Hiring recommendation and Average score. Never generate a positive summary if hiring recommendation = NO HIRE, and never generate a negative summary if score > 7.

### 2️⃣ Core Technical Strengths (Max 3)
- MANDATORY FIX: Technical strengths MUST come ONLY from candidate answers.
- Never infer strengths from questions asked, topics covered, or assumptions.
- If answers are irrelevant, random text, gibberish, empty, or score <= 2, THEN REPLACE ENTIRE SECTION WITH EXACTLY:
"No technical strengths identified due to lack of relevant responses."

### 3️⃣ Identified Skill Gaps (Max 3)
- Max 3 bullet points total.
- Merge repeated gaps. One-line bullets only.
- Example style: "• No understanding of core concepts" or "• Weak software engineering fundamentals"

### 4️⃣ Structured Learning Roadmap
- Short actionable items.
- If score <= 2, show ONLY 2 roadmap bullets. Each bullet = one short line.
- Otherwise, max 3 bullets.

FINAL REPORT FORMAT:
# 📋 RECRUITER TECHNICAL EVALUATION REPORT
- Role: {job_role}
- Candidate Performance Score: X/10
- Hiring Recommendation: [DECISION]

### 1️⃣ Executive Summary
[Max 3 lines summarizing technical readiness or the mandatory failure text]

### 2️⃣ Core Technical Strengths (Max 3)
* [Strength 1]
* [Strength 2]
* [Strength 3]
(Or the mandatory failure text with NO bullets if score <= 2)

### 3️⃣ Identified Skill Gaps (Max 3)
* [Gap 1]
* [Gap 2]
* [Gap 3]

### 4️⃣ Structured Learning Roadmap
* [Actionable Item 1]
* [Actionable Item 2]
* [Actionable Item 3]

---
*End of Recruiter Evaluation Report*
"""
)


role_suggestion_prompt_template = PromptTemplate(
    input_variables=["resume_text", "predefined_roles"],
    template="""You are an expert career counselor and technical recruiter.
Analyze the following resume text and suggest the most suitable job role from this predefined list:
{predefined_roles}

Resume Content:
{resume_text}

CRITICAL ROLE SELECTION RULES

You MUST compare the resume against ALL available roles before choosing.

You are NOT allowed to default to Data Scientist or Data Analyst.

You can ONLY choose Data Scientist or Data Analyst if the resume contains
CLEAR and MULTIPLE evidence of data-domain skills such as:

Machine Learning
Deep Learning
Statistics
Model training
Scikit-learn / TensorFlow / PyTorch
Data visualization tools (Power BI / Tableau)
SQL + Data analysis context
Jupyter / Pandas / NumPy

If these skills are NOT strongly present,
you MUST eliminate Data Scientist and Data Analyst from consideration.

If a resume contains strong backend, frontend, java, devops, cloud,
mobile, security, or database skills — those roles MUST be preferred.

You must pick the role with the HIGHEST number of matching skills.
You must not guess.
You must not choose a role with weak evidence.

FINAL DECISION ALGORITHM

1. Count matched skills for EACH role.
2. Remove roles with weak evidence (<3 matching skills).
3. From remaining roles, pick the role with MAX skill overlap.
4. If no role has strong evidence, return "Software Developer".
5. Never default to any role.

Provide your suggestion in valid JSON format ONLY, without markdown fences or other text:
{{
  "suggested_role": "<the exact role name from the predefined list>",
  "explanation": "<a short 1-2 sentence explanation of why this role was chosen based on the skills and experience in the resume>"
}}

Return ONLY valid JSON.
Do not explain your reasoning.
Do not add extra text.
"""
)
