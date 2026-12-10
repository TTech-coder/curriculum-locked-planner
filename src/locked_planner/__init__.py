"""Curriculum-locked planning: the model chooses outcome IDs, code inserts the official wording."""

from .curriculum import Curriculum, UnknownOutcomeError, load_curriculum
from .pipeline import Result, generate
from .render import render_outcomes, render_plan, verify_document
from .schema import Activity, PlanSelection
from .wording import WordingResult, compare

__all__ = [
    "Activity", "Curriculum", "PlanSelection", "Result", "UnknownOutcomeError",
    "WordingResult", "compare", "generate", "load_curriculum", "render_outcomes", "render_plan",
    "verify_document",
]
