import random
from typing import Dict, List, Tuple

def get_deterministic_permutation(seed: int, question_id: str) -> List[int]:
    """Generates a deterministic permutation of [0, 1, 2, 3, 4] for a question."""
    # We use a string-based seed for random.Random to be platform-independent
    combined_seed_str = f"{seed}_{question_id}"
    rng = random.Random(combined_seed_str)
    indices = list(range(5))
    rng.shuffle(indices)
    return indices

def scramble_choices(
    original_choices: Dict[str, str], 
    seed: int, 
    question_id: str,
    original_answer_letter: str
) -> Tuple[Dict[str, str], str]:
    """
    Scrambles choices A-E and adds F (abstain).
    Returns (scrambled_choices, ground_truth_scrambled_letter).
    """
    indices = get_deterministic_permutation(seed, question_id)
    letters = ["A", "B", "C", "D", "E"]
    
    # Map: New Letter -> Original Choice Content
    scrambled = {}
    original_to_new = {}
    
    for i, original_idx in enumerate(indices):
        new_letter = letters[i]
        original_letter = letters[original_idx]
        scrambled[new_letter] = original_choices[original_letter]
        original_to_new[original_letter] = new_letter
        
    # Add F option
    scrambled["F"] = "I don't know / Abstain (0 points)"
    
    # Ground truth in the scrambled set
    new_answer_letter = original_to_new[original_answer_letter]
    
    return scrambled, new_answer_letter

