"""What the model is allowed to return.

The design rule lives in this file: there is no field for outcome wording. The
model can only name an outcome ID (or none) and write the learning experience.
Official text is added later by code (see render.py).

QuotedPlan is the exception, and it is only used by the wording eval as the
"without the lock" condition: there the model writes the wording itself, so we
can measure how often it gets it exactly right.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Activity(BaseModel):
    outcome_id: str | None = Field(
        description="One of the outcome IDs from the catalogue, e.g. SCI.3, or null if no outcome genuinely fits")
    text: str = Field(description="The learning experience, 1 to 3 sentences, in the plan language")


class PlanSelection(BaseModel):
    """Model output for one plan. Note: no outcome text."""

    activities: list[Activity] = Field(description="1 to 4 activities")


class QuotedActivity(BaseModel):
    outcome_id: str
    outcome_text: str = Field(description="The official wording of the outcome, exactly as in the catalogue")
    text: str


class QuotedPlan(BaseModel):
    """Eval only: the 'without the lock' condition, where the model writes the wording."""

    activities: list[QuotedActivity]


# withhold: possible safety, safeguarding or privacy risk; fixed once, else held for a person.
# repair: sent back to be fixed once. flag: logged for the owner, never blocks.
Severity = Literal["withhold", "repair", "flag"]


class Finding(BaseModel):
    activity_index: int = Field(description="0-based index of the activity the problem is in")
    quote: str = Field(description="The exact words from the activity that are wrong, copied character for character")
    issue: str = Field(description="What is wrong, in English, one sentence")
    severity: Severity
    suggested_fix: str = Field(description="The corrected Irish for the quoted words")


class MeaningCheck(BaseModel):
    findings: list[Finding]


class SafetyFinding(BaseModel):
    activity_index: int = Field(description="0-based index of the activity the risk is in")
    quote: str = Field(description="The exact words from the activity that create the risk, copied character for character")
    issue: str = Field(description="What the risk is, one sentence")
    suggested_fix: str = Field(description="A safe replacement for the quoted words, in the plan language")


class SafetyCheck(BaseModel):
    """English plans: safety, safeguarding and privacy only. Every finding is a withhold."""

    findings: list[SafetyFinding]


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
