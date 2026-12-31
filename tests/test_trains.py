"""Tests for the train layer (rebuildfleet.trains) and its
interlock: the fleet works inside a railway, and the
possession is something the trains leave behind, not a pair
of clock times.
"""
from rebuildfleet.models import Robot, RobotType, Task, Zone
from rebuildfleet.safety import check_assignment
from rebuildfleet.scheduler import NightPlan
from rebuildfleet.trains import DEFAULT_SERVICE
from simulate_night import build_demo_plan


def hm(hh, mm, next_day=False):
    return hh * 60 + mm + (1440 if next_day else 0)


def test_possession_is_derived_from_the_trains():
    lo, hi = DEFAULT_SERVICE.possession_window()
    assert lo == hm(1, 30, True)   # last train 01:22 + 8 min
    assert hi == hm(5, 22, True)   # first train 05:30 - 8 min


def test_no_trains_inside_the_possession():
    lo, hi = DEFAULT_SERVICE.possession_window()
    assert DEFAULT_SERVICE.passes_between(lo, hi) == []


def test_evening_trains_pass_on_headway():
    passes = DEFAULT_SERVICE.passes_between(hm(23, 0),
                                            hm(23, 30))
    assert passes == [hm(23, 0), hm(23, 5), hm(23, 10),
                      hm(23, 15), hm(23, 20), hm(23, 25)]


def test_track_task_during_service_refused_by_the_train():
    plan = NightPlan("Greenwood")
    t = Task(Robot("R4-1", RobotType.CRAWLER), Zone.TRACK,
             "on the track while trains run", hm(23, 30), 30)
    v = plan.add(t)
    assert any("train passing at 23:30" in s for s in v)
    assert plan.tasks == []


def test_track_task_inside_possession_accepted():
    t = Task(Robot("R4-1", RobotType.CRAWLER), Zone.TRACK,
             "track inspection in the possession",
             hm(1, 40, True), 120)
    assert check_assignment(t, NightPlan("Greenwood").night) \
        == []


def test_track_task_too_close_to_first_train_refused():
    # Ends 05:25 - inside the 8-minute margin before the
    # 05:30 first train. The clock rules refuse it too; the
    # train rule names the physical reason.
    t = Task(Robot("R4-1", RobotType.CRAWLER), Zone.TRACK,
             "cutting it fine against the morning",
             hm(5, 5, True), 20)
    v = check_assignment(t, NightPlan("Greenwood").night)
    assert any("train passing at 05:30" in s for s in v)


def test_demo_night_clears_the_track_ahead_of_the_train():
    plan = build_demo_plan("Greenwood")
    report = plan.simulate(inspector="Crew lead")
    assert report["handback_complete"] is True
    clear = report["trains"]["track_clear_at"]
    assert clear is not None
    assert clear <= report["trains"]["possession"][1]
    log = "\n".join(report["events"])
    assert "last train clears the station" in log
    assert "possession opens" in log
