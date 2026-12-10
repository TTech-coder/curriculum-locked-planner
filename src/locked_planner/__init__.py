"""Curriculum-locked planning: the model chooses outcome IDs, code inserts the official wording."""

from .curriculum import Curriculum, UnknownOutcomeError, load_curriculum
from .pipeline import Result, generate
from .render import render_outcomes, render_plan
from .schema import Activity, PlanSelection

__all__ = [
    "Activity", "Curriculum", "PlanSelection", "Result", "UnknownOutcomeError",
    "generate", "load_curriculum", "render_outcomes", "render_plan",
]
