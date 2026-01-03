import json
import re
from typing import Dict, Optional, Tuple

def build_prompt(question_prompt: str, choices: Dict[str, str], with_explanation: bool = False) -> str:
    """Builds the 0-shot prompt for the model."""
    choices_str = "\n".join([f"{k}) {v}" for k, v in sorted(choices.items())])
    
    if with_explanation:
        answer_rules = """ANSWER RULES:
1. You must respond exclusively in JSON format.
2. The JSON must contain two keys:
   - "answer": the letter of your choice (A, B, C, D, E, or F)
   - "explanation": a brief one-sentence explanation (max 150 characters)
3. Keep the explanation concise and to one line.

EXAMPLE RESPONSE:
{{"answer": "C", "explanation": "This condition matches the classic presentation described."}}"""
    else:
        answer_rules = """ANSWER RULES:
1. You must respond exclusively in JSON format.
2. The JSON must contain a single key "answer" whose value is the letter of your choice (A, B, C, D, E, or F).
3. Do not add explanations or other text.

EXAMPLE RESPONSE:
{{"answer": "C"}}"""
    
    prompt = f"""You are a medical expert taking the Italian State Exam for Medical Specializations (SSM).
Answer the following multiple-choice question by selecting the correct option.
If you are unsure, you can choose option 'F' to abstain and not lose points.

QUESTION:
{question_prompt}

OPTIONS:
{choices_str}

{answer_rules}

JSON RESPONSE:"""
    return prompt

def parse_json_answer(response_text: str, with_explanation: bool = False) -> Tuple[str, Optional[str]]:
    """
    Parses the JSON response and extracts the answer letter and optionally explanation.
    Returns ('F', None) on failure.
    """
    try:
        # Try to find JSON block if model added text
        clean_text = response_text.strip()
        if not clean_text:
            return ("F", None)
            
        # Look for something that looks like JSON
        match = re.search(r'\{.*\}', clean_text.replace('\n', ' '), re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            ans = str(data.get("answer", "F")).upper().strip()
            if ans in ["A", "B", "C", "D", "E", "F"]:
                explanation = None
                if with_explanation:
                    explanation = data.get("explanation", "").strip()
                    # Limit explanation length
                    if explanation and len(explanation) > 150:
                        explanation = explanation[:147] + "..."
                return (ans, explanation)
                
        # Fallback: maybe it just returned the letter
        if clean_text.upper() in ["A", "B", "C", "D", "E", "F"]:
            return (clean_text.upper(), None)
            
    except Exception:
        pass
    return ("F", None)

