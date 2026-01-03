import click
import json
from pathlib import Path
from tqdm import tqdm
from datetime import datetime
import sys
import os
import time

# Add the parent directory to sys.path to allow for relative imports
sys.path.append(str(Path(__file__).parent))

from dataset_loader import load_ssm_dataset
from scramble import scramble_choices
from prompting import build_prompt, parse_json_answer
from openrouter_client import call_openrouter

@click.command()
@click.option("--model", required=True, help="OpenRouter model ID (e.g., 'anthropic/claude-3-opus').")
@click.option("--years", multiple=True, type=int, help="Years to include (e.g., --years 2024 --years 2025).")
@click.option("--seed", type=int, default=14, help="Seed for choice scrambling.")
@click.option("--dataset-dir", default="data/processed", help="Directory for processed JSON datasets.")
@click.option("--out-dir", default="results", help="Directory to save results.")
@click.option("--limit", type=int, help="Limit number of questions (for testing).")
@click.option("--delay", type=float, default=1, help="Delay in seconds between API requests (to avoid rate limits).")
@click.option("--with-explanation", is_flag=True, help="Enable model to provide a brief one-sentence explanation.")
def main(model, years, seed, dataset_dir, out_dir, limit, delay, with_explanation):
    """Run 0-shot SSM benchmark on OpenRouter models."""
    # Load dataset
    click.echo(f"Loading dataset from {dataset_dir} for years {years if years else 'all'}...")
    questions = load_ssm_dataset(dataset_dir, years=list(years) if years else None)
    
    if not questions:
        click.echo("No questions found.")
        return

    if limit:
        questions = questions[:limit]
        
    click.echo(f"Found {len(questions)} questions.")
    
    results = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model_name = model.replace("/", "_")
    
    # Ensure out_dir exists
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    
    final_filename = out_path / f"openrouter_{safe_model_name}_{timestamp}.json"
    
    click.echo(f"Running inference with model: {model}")
    
    for q in tqdm(questions):
        # Scramble choices
        scrambled_choices, ground_truth_scrambled = scramble_choices(
            q.choices, seed, q.id, q.answer
        )
        
        # Build prompt
        prompt = build_prompt(q.prompt, scrambled_choices, with_explanation=with_explanation)
        
        # Call API (with images if available)
        image_paths = q.images if q.images else None
        raw_response = call_openrouter(
            model, 
            prompt, 
            image_paths=image_paths,
            dataset_dir=dataset_dir
        )
        
        # Add delay between requests to avoid rate limits
        if delay > 0:
            time.sleep(delay)
        
        # Parse answer
        predicted_answer, explanation = parse_json_answer(raw_response, with_explanation=with_explanation)
        
        # Score
        correct = predicted_answer == ground_truth_scrambled
        if correct:
            score_delta = 1.0
        elif predicted_answer == "F":
            score_delta = 0.0
        else:
            score_delta = -0.25
            
        result_entry = {
            "question_id": q.id,
            "year": q.year,
            "predicted_answer": predicted_answer,
            "ground_truth_original": q.answer,
            "ground_truth_scrambled": ground_truth_scrambled,
            "scrambled_choices": scrambled_choices,
            "correct": correct,
            "score_delta": score_delta,
            "raw_response": raw_response
        }
        if with_explanation and explanation:
            result_entry["explanation"] = explanation
        
        results.append(result_entry)
        
    # Write results
    unique_years = sorted(list(set(q.year for q in questions)))
    output_data = {
        "model": model,
        "run_seed": seed,
        "timestamp": timestamp,
        "inference_mode": "0-shot",
        "with_explanation": with_explanation,
        "years": unique_years,
        "results": results,
        "summary": {
            "total_questions": len(results),
            "correct": sum(1 for r in results if r["correct"]),
            "score": sum(r["score_delta"] for r in results)
        }
    }
    
    with open(final_filename, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
        
    click.echo(f"\nResults saved to {final_filename}")
    click.echo(f"Total Score: {output_data['summary']['score']:.2f} / {output_data['summary']['total_questions']}")

if __name__ == "__main__":
    main()

