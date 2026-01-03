#!/usr/bin/env python3
"""
Batch process all SSM PDFs in data/raw/ directory.
"""
import sys
import json
import click
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent / "src"))

from parser.ssm_pdf import parse_ssm_pdf
from parser.ssm_pdf_legacy import parse_ssm_pdf_legacy

@click.command()
@click.option("--input-dir", type=click.Path(exists=True), default="data/raw", help="Directory containing SSM PDFs.")
@click.option("--output-dir", type=click.Path(), default="data/processed", help="Directory for output JSON files.")
@click.option("--image-dir", type=click.Path(), default="data/processed/images", help="Directory for extracted images.")
@click.option("--save-interim", is_flag=True, help="Save debug text to data/interim/.")
def main(input_dir: str, output_dir: str, image_dir: str, save_interim: bool):
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    
    pdf_files = sorted(input_path.glob("ssm*.pdf"))
    
    if not pdf_files:
        click.echo(f"No SSM PDFs found in {input_path}")
        return
    
    click.echo(f"Found {len(pdf_files)} PDFs to process:")
    for pdf in pdf_files:
        click.echo(f"  - {pdf.name}")
    click.echo()
    
    total_questions = 0
    
    for pdf_path in pdf_files:
        # Extract year from filename (e.g., ssm2024.pdf -> 2024)
        year_match = pdf_path.stem.replace("ssm", "")
        try:
            year = int(year_match)
        except ValueError:
            click.echo(f"Could not parse year from {pdf_path.name}, skipping...")
            continue
        
        img_dir = Path(image_dir) / pdf_path.stem
        img_dir.mkdir(parents=True, exist_ok=True)
        
        # Use legacy parser for 2020-2024
        use_legacy = year < 2025
        parser_func = parse_ssm_pdf_legacy if use_legacy else parse_ssm_pdf
        parser_name = "legacy" if use_legacy else "modern"
        
        click.echo(f"Processing {pdf_path.name} (year={year}, parser={parser_name})...")
        
        try:
            questions, debug_text = parser_func(pdf_path, year, image_dir=img_dir)
            
            if save_interim:
                interim_path = Path("data/interim") / f"{pdf_path.stem}.txt"
                interim_path.parent.mkdir(parents=True, exist_ok=True)
                with open(interim_path, "w", encoding="utf-8") as f:
                    f.write(debug_text)
            
            out_path = output_path / f"{pdf_path.stem}.json"
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump([q.model_dump() for q in questions], f, indent=2, ensure_ascii=False)
            
            click.echo(f"  -> {len(questions)} questions saved to {out_path}")
            total_questions += len(questions)
            
        except Exception as e:
            click.echo(f"  -> ERROR: {e}")
    
    click.echo()
    click.echo(f"Done! Processed {total_questions} questions total across {len(pdf_files)} files.")

if __name__ == "__main__":
    main()

