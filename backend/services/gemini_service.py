import os
import time
import re
from google import genai
from google.genai.types import GenerateContentConfig
from backend.config import GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3, GEMINI_API_KEY_4

class LLMUnavailableError(Exception):
    """Custom exception raised when Gemini fails or is unavailable."""
    pass

# Initialize generative AI clients
api_keys = [k for k in (GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3, GEMINI_API_KEY_4) if k and "your_key_here" not in str(k).lower() and k.strip()]
clients = [genai.Client(api_key=key.strip()) for key in api_keys]

# Define safety settings if necessary, but we can stick to defaults.
# "gemini-1.5-flash" is deprecated/missing, using "gemini-2.5-flash" instead to ensure it works.
MODEL_NAME = "gemini-2.5-flash"

current_key_idx = 0

def _call_gemini(prompt: str, temperature: float) -> str:
    global current_key_idx
    if not clients:
        raise LLMUnavailableError("No valid GEMINI_API_KEY configured.")
    
    last_exception = None
    print(f"🔄 Next request → starting from KEY_{current_key_idx+1}")
    
    # Try each key at most once per request
    for _ in range(len(clients)):
        idx = current_key_idx
        client = clients[idx]

        try:
            print(f"🔥 Using KEY_{idx+1}")
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=GenerateContentConfig(
                    temperature=temperature
                )
            )
            if not response or not response.text:
                raise LLMUnavailableError("Received empty response from Gemini.")
            
            print(f"✅ GEMINI RESPONSE RECEIVED (From KEY_{idx+1})")
            return response.text.strip()
            
        except Exception as e:
            error_str = str(e)
            last_exception = e
            
            if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str or "quota" in error_str.lower():
                print(f"⚠️ Trying KEY_{idx+1} → quota exceeded")
                time.sleep(1.0) # Small backoff to let the token bucket refill slightly
            else:
                print(f"⚠️ Trying KEY_{idx+1} → failed: {error_str}")
            
            # Instantly switch pointer to the next key
            current_key_idx = (current_key_idx + 1) % len(clients)
            print(f"🔄 Switching to KEY_{current_key_idx+1}")
                    
    # If we reach here, all keys failed on this single request
    raise LLMUnavailableError(f"All Gemini API Keys Failed. Last Error: {str(last_exception)}")

def generate_question(prompt: str) -> str:
    """Generate question with temperature 0.7"""
    return _call_gemini(prompt, 0.7)

def evaluate_answer(prompt: str) -> str:
    """Evaluate answer with temperature 0.3"""
    # Fix Fake Strengths Bug: We inject the evaluation rule dynamically here or via ai_service
    # Wait, the prompt template will be formatted in ai_service and passed here.
    # The requirement said to "Update evaluation prompt rules: If answer is gibberish..."
    # The user said: "Update evaluation prompt rules: If answer is: gibberish, under 10 words... Then: Score MUST be between 0-2, Strengths MUST be empty list []"
    # We can append this to the prompt string before passing to Gemini.
    enhanced_prompt = prompt + """

CRITICAL ADDITIONAL RULE:
If the candidate's answer is:
- random text/gibberish
- under 10 words
- lacks any real technical terms
Then you MUST return a score between 0-2 and the 'strengths' array MUST be completely empty []. Do not invent any strengths.
"""
    return _call_gemini(enhanced_prompt, 0.3)

def generate_report(prompt: str) -> str:
    """Generate final report with temperature 0.4"""
    return _call_gemini(prompt, 0.4)

def analyze_role(role: str) -> str:
    """Analyze a role to extract domain, core skills, tools, and topics for interview."""
    prompt = f"""You are a senior technical interviewer.

Your job is to analyse a job role and extract:
1) Primary domain
2) Core skills
3) Typical responsibilities
4) Key tools/technologies

Return STRICT JSON:

{{
  "domain": "",
  "core_skills": [],
  "tools": [],
  "topics_for_interview": []
}}

Role: {role}

Example output for "UI UX Designer":

{{
 "domain": "Product Design",
 "core_skills": ["User research","Wireframing","Prototyping","Usability"],
 "tools": ["Figma","Adobe XD"],
 "topics_for_interview": ["UX fundamentals","Design thinking","Usability testing","User research"]
}}"""
    return _call_gemini(prompt, 0.4)

