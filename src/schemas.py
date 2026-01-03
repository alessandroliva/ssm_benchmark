from typing import Dict, Literal, List
from pydantic import BaseModel, Field, field_validator

class QuestionExample(BaseModel):
    id: str = Field(..., description="Unique question ID from the PDF (codice domanda)")
    year: int = Field(..., description="Year of the SSM test")
    source_pdf: str = Field(..., description="Name of the source PDF file")
    question_number: int = Field(..., description="Question number in the test")
    prompt: str = Field(..., description="The question stem")
    choices: Dict[Literal["A", "B", "C", "D", "E"], str] = Field(
        ..., description="The five multiple-choice options"
    )
    answer: Literal["A", "B", "C", "D", "E"] = Field(
        ..., description="The correct answer letter"
    )
    images: List[str] = Field(
        default_factory=list, description="List of paths to associated images"
    )

    @field_validator("choices")
    @classmethod
    def validate_choices_count(cls, v: Dict[str, str]) -> Dict[str, str]:
        if len(v) != 5:
            raise ValueError("Exactly 5 choices (A, B, C, D, E) must be provided.")
        return v

    @field_validator("prompt", "id")
    @classmethod
    def validate_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field cannot be empty.")
        return v.strip()
