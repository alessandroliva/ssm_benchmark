import sys
import json
import click
from pathlib import Path
from pydantic import ValidationError

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from schemas import QuestionExample

@click.command()
@click.argument("dataset_path", type=click.Path(exists=True))
def main(dataset_path: str):
    path = Path(dataset_path)
    
    click.echo(f"Validating {path}...")
    
    errors = 0
    total = 0
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            questions_data = json.load(f)
            
        if not isinstance(questions_data, list):
            click.echo("Error: JSON root must be a list of questions.")
            sys.exit(1)
            
        for i, data in enumerate(questions_data, 1):
            total += 1
            try:
                QuestionExample(**data)
            except ValidationError as e:
                click.echo(f"Question {i} (ID: {data.get('id', 'N/A')}): Validation error: {e}")
                errors += 1
    except json.JSONDecodeError as e:
        click.echo(f"Failed to parse JSON: {e}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"An error occurred: {e}")
        sys.exit(1)
                
    if errors == 0:
        click.echo(f"Success! All {total} questions are valid.")
    else:
        click.echo(f"Found {errors} errors in {total} questions.")
        sys.exit(1)

if __name__ == "__main__":
    main()

