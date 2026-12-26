"""Safe allowlisted task handlers for EdgePower workers."""

from .runner import available_tasks, run_task

__all__ = ["available_tasks", "run_task"]
__version__ = "0.1.0"
