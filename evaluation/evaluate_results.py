import click
import json
from pathlib import Path

@click.command()
@click.argument("results_file", type=click.Path(exists=True))
def main(results_file):
    """Evaluate benchmark results and print score summary."""
    with open(results_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    results = data["results"]
    total = len(results)
    
    if total == 0:
        click.echo("Empty results file.")
        return

    correct = sum(1 for r in results if r["correct"])
    # Wrong means answered but not correctly
    wrong = sum(1 for r in results if not r["correct"] and r["predicted_answer"] != "F")
    abstained = sum(1 for r in results if r["predicted_answer"] == "F")
    score = sum(r["score_delta"] for r in results)
    
    accuracy = (correct / total) * 100
    accuracy_attempted = (correct / (total - abstained)) * 100 if (total - abstained) > 0 else 0
    
    click.echo("="*40)
    click.echo(f"Benchmark Results: {data['model']}")
    click.echo(f"File: {results_file}")
    click.echo(f"Seed: {data['run_seed']}")
    click.echo(f"Inference Mode: {data.get('inference_mode', 'N/A')}")
    click.echo("="*40)
    click.echo(f"Total Questions:  {total}")
    click.echo(f"Correct:          {correct}")
    click.echo(f"Wrong:            {wrong}")
    click.echo(f"Abstained (F):    {abstained}")
    click.echo("-"*40)
    click.echo(f"Accuracy (Overall):   {accuracy:.2f}%")
    click.echo(f"Accuracy (Attempted): {accuracy_attempted:.2f}%")
    click.echo(f"SSM Score:            {score:.2f} / {total}")
    click.echo("="*40)
    
    # Print errors
    errors = [r for r in results if not r["correct"] and r["predicted_answer"] != "F"]
    if errors:
        click.echo("\nErrors Breakdown (Top 10):")
        for i, err in enumerate(errors[:10]):
            click.echo(f"{i+1}. ID: {err['question_id']} (Year {err['year']})")
            click.echo(f"   Predicted: {err['predicted_answer']} | Correct: {err['ground_truth_scrambled']}")
            
    if abstained > 0:
        click.echo(f"\nAbstained Questions (F): {abstained}")

if __name__ == "__main__":
    main()

