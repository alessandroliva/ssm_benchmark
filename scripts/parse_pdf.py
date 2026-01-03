import sys
import json
import click
from pathlib import Path
from typing import Optional

# Add src to path so we can import our package without installation
sys.path.append(str(Path(__file__).parent.parent / "src"))

from parser.ssm_pdf import parse_ssm_pdf
from parser.ssm_pdf_legacy import parse_ssm_pdf_legacy

@click.command()
@click.option("--pdf", type=click.Path(exists=True), required=True, help="Path to the SSM PDF file.")
@click.option("--out", type=click.Path(), required=True, help="Path to the output JSON file.")
@click.option("--year", type=int, required=True, help="Year of the test (e.g., 2025).")
@click.option("--image-dir", type=click.Path(), default="data/processed/images", help="Directory to save extracted images.")
@click.option("--save-interim", is_flag=True, help="Save reconstructed text to data/interim/.")
@click.option("--legacy", is_flag=True, help="Use legacy parser for 2020-2024 PDFs (checkbox images, answer always A).")
def main(pdf: str, out: str, year: int, image_dir: str, save_interim: bool, legacy: bool):
    pdf_path = Path(pdf)
    out_path = Path(out)
    img_dir = Path(image_dir) / pdf_path.stem
    
    # Auto-detect legacy format based on year if not explicitly set
    use_legacy = legacy or year < 2025
    
    if use_legacy:
        click.echo(f"Processing {pdf_path} with LEGACY parser (2020-2024 format)...")
        parser_func = parse_ssm_pdf_legacy
    else:
        click.echo(f"Processing {pdf_path} with modern parser (2025+ format)...")
        parser_func = parse_ssm_pdf
    
    # Ensure image directory exists
    img_dir.mkdir(parents=True, exist_ok=True)
    
    click.echo("Extracting questions and images...")
    questions, debug_text = parser_func(pdf_path, year, image_dir=img_dir)
    
    if save_interim:
        interim_path = Path("data/interim") / f"{pdf_path.stem}.txt"
        interim_path.parent.mkdir(parents=True, exist_ok=True)
        with open(interim_path, "w", encoding="utf-8") as f:
            f.write(debug_text)
        click.echo(f"Interim debug text saved to {interim_path}")
    
    click.echo(f"Found {len(questions)} questions.")
    
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump([q.model_dump() for q in questions], f, indent=2, ensure_ascii=False)
            
    click.echo(f"Successfully wrote dataset to {out_path}")
    if img_dir.exists() and any(img_dir.iterdir()):
        click.echo(f"Images saved in {img_dir}")

if __name__ == "__main__":
    main()
