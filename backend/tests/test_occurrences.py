from datetime import date, time

from app.core.enums import ExceptionKind
from app.modules.schedules.occurrences import ClosureData, ExceptionData, TemplateData, expand

T = TemplateData(id=1, location_id=10, weekday=1, start_time=time(18), end_time=time(19, 30))


def test_weekly_expansion():
    occ = expand([T], [], [], date(2026, 12, 1), date(2026, 12, 31))
    assert [o.date.day for o in occ] == [1, 8, 15, 22, 29]  # Tuesdays
    assert all(o.status == "scheduled" for o in occ)


def test_validity_window():
    t = TemplateData(
        **{**T.__dict__, "valid_from": date(2026, 12, 9), "valid_until": date(2026, 12, 22)}
    )
    assert [o.date.day for o in expand([t], [], [], date(2026, 12, 1), date(2026, 12, 31))] == [
        15,
        22,
    ]


def test_biweekly_is_anchored():
    t = TemplateData(**{**T.__dict__, "interval_weeks": 2, "valid_from": date(2026, 12, 8)})
    days = [o.date.day for o in expand([t], [], [], date(2026, 12, 1), date(2026, 12, 31))]
    assert days == [8, 22]
    # querying from a later start keeps the same phase
    days = [o.date.day for o in expand([t], [], [], date(2026, 12, 14), date(2026, 12, 31))]
    assert days == [22]


def test_cancel_and_modify_exceptions():
    exc = [
        ExceptionData(1, date(2026, 12, 8), ExceptionKind.CANCELLED, reason="Coach ill"),
        ExceptionData(
            1,
            date(2026, 12, 15),
            ExceptionKind.MODIFIED,
            new_start_time=time(17),
            new_end_time=time(18, 30),
            new_coach_name="Sub",
        ),
    ]
    occ = {o.date.day: o for o in expand([T], exc, [], date(2026, 12, 1), date(2026, 12, 20))}
    assert occ[8].status == "cancelled" and occ[8].note == "Coach ill"
    assert occ[15].status == "modified"
    assert (occ[15].start_time, occ[15].original_start_time, occ[15].coach_name) == (
        time(17),
        time(18),
        "Sub",
    )
    hidden = expand([T], exc, [], date(2026, 12, 1), date(2026, 12, 20), include_cancelled=False)
    assert 8 not in {o.date.day for o in hidden}


def test_location_closure_cancels_everything():
    closure = ClosureData(10, date(2026, 12, 21), date(2027, 1, 3), "Winter break")
    occ = expand([T], [], [closure], date(2026, 12, 15), date(2027, 1, 10))
    status = {o.date: o.status for o in occ}
    assert status[date(2026, 12, 22)] == "cancelled"
    assert status[date(2026, 12, 29)] == "cancelled"
    assert status[date(2027, 1, 5)] == "scheduled"


def test_dst_keeps_wall_clock_time():
    # 2026-03-29 is the DST switch in Europe/Budapest; local times must not shift.
    t = TemplateData(2, 10, 0, time(18), time(19))
    occ = expand([t], [], [], date(2026, 3, 23), date(2026, 4, 5))
    assert [o.start_time for o in occ] == [time(18), time(18)]
