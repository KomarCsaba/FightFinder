from datetime import time

import pytest

from app.collectors.normalizer import (
    NormalizationError,
    detect_level,
    detect_training_type,
    parse_day,
    parse_time_range,
    resolve_sport,
    strip_time_range,
)
from app.core.enums import SkillLevel, TrainingType
from app.core.text import normalize_key


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Hétfő", 0),
        ("K", 1),
        ("SZE", 2),
        ("Csütörtök", 3),
        ("péntek", 4),
        ("SZO", 5),
        ("V", 6),
        ("Monday", 0),
        ("Sat", 5),
        ("vasárnap", 6),
    ],
)
def test_parse_day(text, expected):
    assert parse_day(text) == expected


def test_parse_day_unknown():
    with pytest.raises(NormalizationError):
        parse_day("Időpont")


@pytest.mark.parametrize(
    "text,start,end",
    [
        ("18:00-19:30", time(18), time(19, 30)),
        ("18.00–19.30", time(18), time(19, 30)),
        ("K-1 18:00 - 19:30", time(18), time(19, 30)),
        ("18h-19h30", time(18), time(19, 30)),
        ("6-7:30pm", time(18), time(19, 30)),
        ("11-12pm", time(11), time(12)),
        ("7:00 to 8:00", time(7), time(8)),
    ],
)
def test_parse_time_range(text, start, end):
    assert parse_time_range(text) == (start, end)


def test_strip_time_range():
    assert strip_time_range("17:00-18:30 Kezdő Muay Thai") == "Kezdő Muay Thai"


def test_sport_synonyms():
    aliases = {
        normalize_key(a): s
        for a, s in [
            ("thai box", "muay-thai"),
            ("muay thai", "muay-thai"),
            ("bjj", "bjj"),
            ("no-gi", "no-gi"),
            ("kickbox", "kickboxing"),
            ("box", "boxing"),
            ("boksz", "boxing"),
        ]
    }
    assert resolve_sport("Thaibox", aliases) == "muay-thai"
    assert resolve_sport("THAI BOX kezdő", aliases) == "muay-thai"
    assert resolve_sport("No-Gi BJJ", aliases) == "no-gi"  # longest match wins
    assert resolve_sport("Kickbox haladó", aliases) == "kickboxing"  # not 'box'
    assert resolve_sport("Boksz alapok", aliases) == "boxing"
    assert resolve_sport("Jóga", aliases) is None


def test_level_and_type_detection():
    assert detect_level("Kezdő Muay Thai") == SkillLevel.BEGINNER
    assert detect_level("Középhaladó") == SkillLevel.INTERMEDIATE
    assert detect_level("Haladó kickbox") == SkillLevel.ADVANCED
    assert detect_level("Muay Thai") == SkillLevel.ALL
    assert detect_training_type("Muay Thai sparring") == TrainingType.SPARRING
    assert detect_training_type("BJJ Open Mat") == TrainingType.OPEN_MAT
