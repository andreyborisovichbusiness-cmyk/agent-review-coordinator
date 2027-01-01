"""Version-aware, single-event-loop agent coordination."""

from .core import (
    Assignment,
    BudgetExceeded,
    CapacityExceeded,
    Coordinator,
    InvalidReport,
    Report,
    Reviewer,
    Stats,
    Superseded,
    TransientError,
)
from .reviews import review_document
from .workflow import Step, parse_plan, run_workflow

__version__ = "0.2.3"
__all__ = [
    "Step",
    "parse_plan",
    "run_workflow",
    "Assignment",
    "BudgetExceeded",
    "CapacityExceeded",
    "Coordinator",
    "InvalidReport",
    "Report",
    "Reviewer",
    "Stats",
    "Superseded",
    "TransientError",
    "review_document",
]
