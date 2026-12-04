from dataclasses import dataclass

from app.collectors.base import NormalizedClass
from app.core.timeutil import minutes

MIN_DURATION, MAX_DURATION = 20, 240
EARLIEST, LATEST = 5 * 60, 23 * 60 + 59


@dataclass
class ValidationIssue:
    item: NormalizedClass
    message: str


def validate(items: list[NormalizedClass]) -> tuple[list[NormalizedClass], list[ValidationIssue]]:
    ok: list[NormalizedClass] = []
    issues: list[ValidationIssue] = []
    seen: set[tuple] = set()
    for c in items:
        start, end = minutes(c.start_time), minutes(c.end_time)
        dur = end - start
        if dur <= 0:
            issues.append(ValidationIssue(c, "end before start"))
        elif not MIN_DURATION <= dur <= MAX_DURATION:
            issues.append(ValidationIssue(c, f"implausible duration {dur} min"))
        elif start < EARLIEST or end > LATEST:
            issues.append(ValidationIssue(c, "outside plausible opening hours"))
        elif c.key in seen:
            issues.append(ValidationIssue(c, "duplicate"))
        else:
            seen.add(c.key)
            ok.append(c)
    return ok, issues
