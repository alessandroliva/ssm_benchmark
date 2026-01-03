import pdfplumber
from pathlib import Path
from typing import Optional

def extract_text_from_pdf(pdf_path: Path) -> Optional[str]:
    """
    Extracts selectable text from a PDF file using pdfplumber.
    Returns the full text as a normalized string.
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    full_text = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    full_text.append(text)
    except Exception as e:
        print(f"Error extracting text from {pdf_path}: {e}")
        return None

    return "\n".join(full_text)

def save_interim_text(text: str, output_path: Path):
    """Saves extracted text to an interim file for debugging or inspection."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)

