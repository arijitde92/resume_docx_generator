"""Validation result types."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ValidationFailure:
    """One failed sanity check."""

    check: str
    message: str


@dataclass
class ValidationReport:
    """Outcome of all post-render checks on a generated document."""

    failures: list[ValidationFailure] = field(default_factory=list)
    checks_run: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """True when every check succeeded."""
        return not self.failures

    def add_failure(self, check: str, message: str) -> None:
        """Record a failed check."""
        self.failures.append(ValidationFailure(check=check, message=message))

    def as_details(self) -> list[dict[str, Any]]:
        """Failures in the API error-envelope ``details`` shape."""
        return [{"check": f.check, "message": f.message} for f in self.failures]
