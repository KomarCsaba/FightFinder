import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def strip_accents(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))


def normalize_key(value: str) -> str:
    """'Thai box' -> 'thaibox', 'Ökölvívás' -> 'okolvivas', 'K-1' -> 'k1'."""
    return _NON_ALNUM.sub("", strip_accents(value).lower())


def slugify(value: str) -> str:
    return _NON_ALNUM.sub("-", strip_accents(value).lower()).strip("-")
