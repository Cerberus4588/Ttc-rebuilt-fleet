"""Tests for the rebuild fleet interlocks and scheduler.

One test per safety rule, plus the full-night simulation.
"""
from rebuildfleet.models import Robot, RobotType, Task, Zone
from rebuildfleet.safety import check_assignment
from rebuildfleet.scheduler import NightPlan
from simulate_night import build_demo_plan


def hm(hh, mm, next_day=False):
    return hh * 60 + mm + (1440 if next_day else 0)


def night():
    return NightPlan("Greenwood").night


def test_public_zone_refused():
    t = Task(Robot("R3-1", RobotType.SCRUB), Zone.PLATFORM_PUBLIC,
             "scrub the live platform", hm(23, 0), 30)
    v = check_assignment(t, night())
    assert any("public zone" in s for s in v)


def test_work_zone_during_service_allowed():
    t = Task(Robot("R1-1", RobotType.SURVEY), Zone.CONCOURSE_WORK,
             "laser scan behind hoarding", hm(23, 0), 60)
    assert check_assignment(t, night()) == []


def test_crawler_only_on_track():
    t = Task(Robot("R4-1", RobotType.CRAWLER), Zone.PLATFORM_WORK,
             "crawler on the platform", hm(1, 40, True), 60)
    v = check_assignment(t, night())
    assert any("outside the track zone" in s for s in v)


def test_crawler_needs_possession():
    t = Task(Robot("R4-1", RobotType.CRAWLER), Zone.TRACK,
             "track inspection during service", hm(23, 30), 30)
    v = check_assignment(t, night())
    assert any("possession" in s for s in v)


def test_only_crawler_on_track():
    t = Task(Robot("R2-1", RobotType.MULE), Zone.TRACK,
             "mule on the track", hm(2, 0, True), 30)
    v = check_assignment(t, night())
    assert any("only the track crawler" in s for s in v)


def test_demolition_needs_sealed_zone_and_operator():
    bare = Task(Robot("R5-1", RobotType.DEMOLITION),
                Zone.CLOSED_SHAFT, "break through",
                hm(1, 35, True), 60)
    v = check_assignment(bare, night())
    assert any("not sealed" in s for s in v)
    assert any("named human operator" in s for s in v)
    ok = Task(Robot("R5-1", RobotType.DEMOLITION),
              Zone.CLOSED_SHAFT, "break through",
              hm(1, 35, True), 60,
              operator="Crew lead", zone_sealed=True)
    assert check_assignment(ok, night()) == []


def test_demolition_outside_closed_zone_refused():
    t = Task(Robot("R5-1", RobotType.DEMOLITION),
             Zone.PLATFORM_WORK, "demo on the platform",
             hm(1, 35, True), 60,
             operator="Crew lead", zone_sealed=True)
    v = check_assignment(t, night())
    assert any("outside a closed zone" in s for s in v)


def test_task_past_recall_refused():
    t = Task(Robot("R3-1", RobotType.SCRUB), Zone.CONCOURSE_WORK,
             "scrub past recall", hm(4, 30, True), 60)
    v = check_assignment(t, night())
    assert any("recall" in s for s in v)


def test_battery_reserve_enforced():
    tired = Robot("R2-1", RobotType.MULE, battery=25.0)
    t = Task(tired, Zone.PLATFORM_WORK, "long material run",
             hm(23, 0), 60)  # drains 12 -> 13% < 20% reserve
    v = check_assignment(t, night())
    assert any("reserve" in s for s in v)


def test_plan_refuses_and_keeps_reasons():
    plan = NightPlan("Greenwood")
    bad = Task(Robot("R4-1", RobotType.CRAWLER), Zone.TRACK,
               "crawler out during service", hm(23, 30), 30)
    assert plan.add(bad) != []
    assert plan.tasks == []
    assert len(plan.refused) == 1


def test_demo_night_completes_handback():
    plan = build_demo_plan("Greenwood")
    assert len(plan.refused) == 1  # the deliberate bad order
    report = plan.simulate(inspector="Crew lead")
    assert report["handback_complete"] is True
    assert report["reopens"].startswith("05:30")
    assert all(r["docked"] for r in report["robots"].values())
    assert all(r["battery"] >= 20 for r in report["robots"].values())


def test_handback_blocked_without_inspector():
    plan = build_demo_plan("Greenwood")
    report = plan.simulate(inspector="")
    assert report["handback_complete"] is False
    assert report["reopens"] == "HELD"
