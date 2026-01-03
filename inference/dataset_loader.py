import json
from pathlib import Path
from typing import List, Optional
import sys

# Add src to path to import schemas
sys.path.append(str(Path(__file__).parent.parent / "src"))
from schemas import QuestionExample

def load_ssm_dataset(
    dataset_dir: str = "data/processed", 
    years: Optional[List[int]] = None
) -> List[QuestionExample]:
    """Loads processed SSM datasets for specified years or all available."""
    data_path = Path(dataset_dir)
    files = sorted(data_path.glob("ssm*.json"))
    
    all_questions = []
    for f in files:
        # Extract year from filename ssm2024.json -> 2024
        try:
            year_str = f.stem.replace("ssm", "")
            year = int(year_str)
        except ValueError:
            continue
            
        if years and year not in years:
            continue
            
        with open(f, "r", encoding="utf-8") as f_in:
            items = json.load(f_in)
            for item in items:
                all_questions.append(QuestionExample(**item))
                
    return all_questions

