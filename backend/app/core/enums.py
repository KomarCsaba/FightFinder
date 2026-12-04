from enum import StrEnum


class SkillLevel(StrEnum):
    ALL = "all"
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    COMPETITOR = "competitor"


class AgeGroup(StrEnum):
    KIDS = "kids"
    JUNIOR = "junior"
    ADULT = "adult"


class TrainingType(StrEnum):
    TECHNIQUE = "technique"
    SPARRING = "sparring"
    CONDITIONING = "conditioning"
    OPEN_MAT = "open_mat"
    MIXED = "mixed"


class VerificationStatus(StrEnum):
    """Ordered from most to least trustworthy (see docs/architecture/data-quality.md)."""

    OWNER_CONFIRMED = "owner_confirmed"
    SOURCE_VERIFIED = "source_verified"
    NEEDS_REFRESH = "needs_refresh"
    UNCERTAIN = "uncertain"


class TrialOption(StrEnum):
    NONE = "none"
    FREE = "free"
    PAID = "paid"
    UNKNOWN = "unknown"


class ExceptionKind(StrEnum):
    CANCELLED = "cancelled"
    MODIFIED = "modified"  # time / coach / room change for a single date


class PlanKind(StrEnum):
    DROP_IN = "drop_in"  # single session ticket
    PASS = "pass"  # N sessions within validity_days
    UNLIMITED = "unlimited"  # unlimited within validity_days


class SourceKind(StrEnum):
    HTML = "html"
    JS_HTML = "js_html"
    PDF = "pdf"
    IMAGE = "image"
    SPREADSHEET = "spreadsheet"
    CSV = "csv"
    API = "api"
    OWNER = "owner"
    MANUAL = "manual"


class UserRole(StrEnum):
    """Global role. Gym ownership is NOT a global role – see GymMember."""

    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"


class GymMemberRole(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
