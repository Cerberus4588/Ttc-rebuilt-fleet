"""Safety interlocks - the rules from the Fix Map, as code.

Every assignment is checked against every rule before it is
accepted into a night plan. A rule returns a plain-language
violation string; an empty list means the assignment is legal.
These rules are the whole point of the layer: they hold even
when a human dispatcher is tired at 3 a.m.
"""
from .models import (PUBLIC_ZONES, WORK_ZONES, RobotType, Zone)
from .trains import DEFAULT_SERVICE

BATTERY_RESERVE = 20.0  # percent - a robot always keeps this


def check_assignment(task, night):
    """Return the list of safety violations for one task."""
    v = []
    robot, zone = task.robot, task.zone

    # Rule 1 - public half is human-only while the station runs.
    # Robot work happens behind hoarding, or in the possession.
    if zone in PUBLIC_ZONES:
        v.append(
            f"{robot.robot_id}: robots never work in a public zone "
            f"({zone.value}) - riders are there")

    # Rule 2 - the track crawler exists only inside a possession,
    # and only ever on the track.
    if robot.rtype is RobotType.CRAWLER:
        if zone is not Zone.TRACK:
            v.append(f"{robot.robot_id}: track crawler assigned "
                     f"outside the track zone")
        if not (night.in_possession(task.start)
                and night.in_possession(task.end - 1)):
            v.append(f"{robot.robot_id}: track work outside the "
                     f"01:30-05:30 possession")

    # Rule 3 - nothing but the crawler goes on the track.
    if zone is Zone.TRACK and robot.rtype is not RobotType.CRAWLER:
        v.append(f"{robot.robot_id}: only the track crawler may "
                 f"enter the track zone")

    # Rule 4 - demolition only in a sealed closed zone, only in
    # the possession, and only with a named human operator on
    # the remote controls. No exceptions, no autonomous demo.
    if robot.rtype is RobotType.DEMOLITION:
        if zone is not Zone.CLOSED_SHAFT:
            v.append(f"{robot.robot_id}: demolition arm assigned "
                     f"outside a closed zone")
        if not task.zone_sealed:
            v.append(f"{robot.robot_id}: demolition zone is not "
                     f"sealed")
        if not task.operator:
            v.append(f"{robot.robot_id}: demolition requires a "
                     f"named human operator")
        if not (night.in_possession(task.start)
                and night.in_possession(task.end - 1)):
            v.append(f"{robot.robot_id}: demolition outside the "
                     f"01:30-05:30 possession")

    # Rule 5 - heavy work zones (closed shaft, track) are
    # possession-only for every robot type.
    if zone in (Zone.CLOSED_SHAFT, Zone.TRACK):
        if not (night.in_possession(task.start)
                and night.in_possession(task.end - 1)):
            v.append(f"{robot.robot_id}: {zone.value} work "
                     f"outside the possession window")

    # Rule 6 - work-side zones during service hours are fine
    # (behind hoarding), but a task may not END after the
    # 05:00 recall: everything is heading for the dock by then.
    if task.end > night.recall_at and zone is not Zone.HUB:
        v.append(f"{robot.robot_id}: task ends after the 05:00 "
                 f"recall - robots must be docking by then")

    # Rule 7 - battery reserve: a robot never takes a task that
    # would leave it under the reserve away from the dock.
    if zone is not Zone.HUB:
        after = robot.battery_after(task.minutes)
        if after < BATTERY_RESERVE:
            v.append(f"{robot.robot_id}: task would leave battery "
                     f"at {after:.0f}% (reserve is "
                     f"{BATTERY_RESERVE:.0f}%)")

    # Rule 8 - the trains themselves. A track occupation is
    # checked against the actual train movements, not just the
    # clock: no train may pass during the occupation or inside
    # the clear margin after it, and the occupation must sit
    # inside the possession the trains leave behind - last
    # train plus margin to first train minus margin.
    if zone is Zone.TRACK:
        conflict = DEFAULT_SERVICE.track_conflict(task.start,
                                                  task.end)
        if conflict is not None:
            hh, mm = (conflict // 60) % 24, conflict % 60
            v.append(f"{robot.robot_id}: track occupation "
                     f"conflicts with the train passing at "
                     f"{hh:02d}:{mm:02d} - the track belongs to "
                     f"the trains outside the possession they "
                     f"leave (last train + 8 min to first "
                     f"train - 8 min)")

    return v
