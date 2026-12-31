"""Tests for the movement layer (rebuildfleet.layout +
the travelling simulator).

The interlock tests prove a bad ORDER is refused. These
prove the robots can physically carry out a good one: real
routes through the station, real travel time, real battery,
and a recall that is a journey, not a flag.
"""
from rebuildfleet.layout import find_path
from rebuildfleet.models import Robot, RobotType, Task, Zone
from rebuildfleet.scheduler import NightPlan
from simulate_night import build_demo_plan


def hm(hh, mm, next_day=False):
    return hh * 60 + mm + (1440 if next_day else 0)


def test_public_zones_are_unreachable():
    # No edges touch a public zone: there is no route in,
    # for any robot type, from anywhere.
    for rtype in RobotType:
        assert find_path(Zone.HUB, Zone.PLATFORM_PUBLIC,
                         rtype) is None
        assert find_path(Zone.CONCOURSE_WORK,
                         Zone.CONCOURSE_PUBLIC, rtype) is None


def test_only_crawler_has_a_route_to_the_track():
    for rtype in RobotType:
        found = find_path(Zone.HUB, Zone.TRACK, rtype)
        if rtype is RobotType.CRAWLER:
            assert found is not None
            minutes, route = found
            assert route[0] is Zone.HUB
            assert route[-1] is Zone.TRACK
            assert minutes == 9  # 4 + 3 + 2 through the layout
        else:
            assert found is None


def test_every_work_zone_reachable_from_hub():
    for zone in (Zone.STREET, Zone.CONCOURSE_WORK,
                 Zone.PLATFORM_WORK, Zone.CLOSED_SHAFT):
        assert find_path(Zone.HUB, zone, RobotType.MULE) \
            is not None


def test_demo_night_moves_and_docks_in_time():
    plan = build_demo_plan("Greenwood")
    report = plan.simulate(inspector="Crew lead")
    assert report["late"] == []
    assert report["unreachable"] == []
    assert report["handback_complete"] is True
    # Every robot travelled (nobody teleported) and every
    # robot was physically docked by the 05:15 walk-through.
    for rid, state in report["robots"].items():
        assert state["docked_at"] is not None
        assert state["docked_at"] <= 1755
        transit = [s for s in report["tracks"][rid]
                   if s[2] == "transit"]
        assert transit, f"{rid} never moved"


def test_travel_time_can_make_a_task_late():
    # Two tasks back to back in different zones: the second
    # starts 2 minutes after the first ends, but the trip
    # takes 3 - the simulator must say so, not teleport.
    plan = NightPlan("Greenwood")
    mule = Robot("R2-1", RobotType.MULE)
    assert plan.add(Task(mule, Zone.PLATFORM_WORK, "first job",
                         hm(2, 0, True), 30)) == []
    assert plan.add(Task(mule, Zone.CONCOURSE_WORK,
                         "second job, too soon after",
                         hm(2, 32, True), 30)) == []
    report = plan.simulate(inspector="Crew lead")
    assert report["late"] != []
    assert report["handback_complete"] is False


def test_transit_costs_battery():
    plan = build_demo_plan("Greenwood")
    report = plan.simulate(inspector="Crew lead")
    # The crawler works 120 min at 14/hr (28 points) and
    # travels 18 min at half drain (2.1 points): 69.9 left.
    assert report["robots"]["R4-1"]["battery"] == 69.9
