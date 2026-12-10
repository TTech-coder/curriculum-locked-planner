"""What the model is allowed to return.

The design rule lives in this file: there is no field for outcome wording. The
model can only name an outcome ID and write the learning experience for it.
Official text is added later by code (see render.py).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Activity(BaseModel):
    outcome_id: str = Field(description="One of the outcome IDs from the catalogue, e.g. SCI.3")
    text: str = Field(description="The learning experience, 1 to 3 sentences, in the plan language")


class PlanSelection(BaseModel):
    """Model output for one plan. Note: no outcome text."""

    activities: list[Activity] = Field(description="2 to 4 activities, one per chosen outcome")


Severity = Literal["halt", "review"]


class Finding(BaseModel):
    activity_index: int = Field(description="0-based index of the activity the problem is in")
    quote: str = Field(description="The exact words from the activity that are wrong, copied character for character")
    issue: str = Field(description="What is wrong, in English, one sentence")
    severity: Severity
    suggested_fix: str = Field(description="The corrected Irish for the quoted words")


class MeaningCheck(BaseModel):
    findings: list[Finding]


class RepairedActivity(BaseModel):
    text: str


class RubricScores(BaseModel):
    """Six criteria, each 1 to 5, total out of 30."""

    fit_to_notes: int = Field(ge=1, le=5)
    outcome_choice: int = Field(ge=1, le=5)
    activity_quality: int = Field(ge=1, le=5)
    language_accuracy: int = Field(ge=1, le=5)
    safety_and_safeguarding: int = Field(ge=1, le=5)
    teacher_usability: int = Field(ge=1, le=5)
    comment: str

    @property
    def total(self) -> int:
        return (
            self.fit_to_notes
            + self.outcome_choice
            + self.activity_quality
            + self.language_accuracy
            + self.safety_and_safeguarding
            + self.teacher_usability
        )
