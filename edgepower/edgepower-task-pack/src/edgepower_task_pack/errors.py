"""Package exceptions."""


class TaskPackError(Exception):
    """Base exception for task-pack failures."""


class ValidationError(TaskPackError):
    """Raised when task input does not match its schema."""


class TaskExecutionError(TaskPackError):
    """Raised when a safe task cannot be completed."""
