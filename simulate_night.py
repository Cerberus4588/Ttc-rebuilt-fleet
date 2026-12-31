#!/usr/bin/env python3
"""Simulate one rebuild night at a station.

Builds the standard night plan from the Fix Map (Sheet S-110):
evening survey and scanning behind the hoarding while trains
still run, then the possession - demolition in the sealed
shaft, the track crawler out, the mule running materials, the
scrub robot cleaning up - then the 05:00 recall and the human
hand-back walk-through before the first train at 05:30.

One deliberately illegal task is included (the track crawler
sent out at 23:30, during service) to show the interlocks
refusing it. A plan that cannot refuse a bad order is not a
safety system.

Usage: python simulate_night.py [station name]
"""
import sys

from rebuildfleet.models import Robot, RobotType, Task, Zone
from rebuildfleet.scheduler import NightPlan


def hm(hh, mm, next_day=False):
    return hh * 60 + mm + (1440 if next_day else 0)


def build_demo_plan(station):
    plan = NightPlan(station)
    survey = Robot("R1-1", RobotType.SURVEY)
    mule = Robot("R2-1", RobotType.MULE)
    scrub = Robot("R3-1", RobotType.SCRUB)
    crawler = Robot("R4-1", RobotType.CRAWLER)
    demo = Robot("R5-1", RobotType.DEMOLITION)
    scanner = Robot("R6-1", RobotType.SCANNER)

    # Evening, station still open: work-side zones only.
    plan.add(Task(survey, Zone.CONCOURSE_WORK,
                  "laser scan - concourse and platform work half",
                  hm(23, 0), 60))
    plan.add(Task(scanner, Zone.PLATFORM_WORK,
                  "GPR scan of platform edge before any drilling",
                  hm(23, 15), 45))
    # The bad order - must be refused (service hours, no
    # possession, crawler belongs on the track anyway).
    plan.add(Task(crawler, Zone.PLATFORM_WORK,
                  "BAD ORDER: crawler sent out during service",
                  hm(23, 30), 30))
    # Possession, 01:30-05:30.
    plan.add(Task(demo, Zone.CLOSED_SHAFT,
                  "break through the second-exit shaft",
                  hm(1, 35, True), 150,
                  operator="Crew lead (remote controls)",
                  zone_sealed=True))
    plan.add(Task(crawler, Zone.TRACK,
                  "inspect tunnel wall and track bed",
                  hm(1, 40, True), 120))
    plan.add(Task(mule, Zone.PLATFORM_WORK,
                  "material runs - hub to workface and back",
                  hm(2, 0, True), 120))
    plan.add(Task(scrub, Zone.CONCOURSE_WORK,
                  "scrub and dust suppression, work side",
                  hm(3, 30, True), 60))
    return plan


def main():
    station = sys.argv[1] if len(sys.argv) > 1 else "Greenwood"
    plan = build_demo_plan(station)
    print(f"Night plan - {station} (simulated)")
    print(f"  accepted: {len(plan.tasks)} tasks")
    for task, violations in plan.refused:
        print(f"  REFUSED: {task.label}")
        for vio in violations:
            print(f"    - {vio}")
    report = plan.simulate(inspector="Crew lead")
    tr = report["trains"]

    def fmt(m):
        return f"{(m // 60) % 24:02d}:{m % 60:02d}"

    clear = (fmt(tr["track_clear_at"])
             if tr["track_clear_at"] is not None else "n/a")
    print(f"\nTrain system: last train clears "
          f"{fmt(tr['last_train'])} - possession "
          f"{fmt(tr['possession'][0])} to "
          f"{fmt(tr['possession'][1])} - first train "
          f"{fmt(tr['first_train'])} - track clear at {clear}")
    print("\nNight log:")
    for line in report["events"]:
        print(f"  {line}")
    print("\nHow each robot moved:")
    for rid, track in report["tracks"].items():
        legs = [seg for seg in track if seg[2] == "transit"]
        transit_min = sum(b - a for a, b, kind, _ in track
                          if kind == "transit")
        print(f"  {rid}: {len(legs)} trips, {transit_min} min "
              f"travelling")
        for a, b, kind, what in track:
            if kind == "transit":
                print(f"    {(a // 60) % 24:02d}:{a % 60:02d}-"
                      f"{(b // 60) % 24:02d}:{b % 60:02d}  {what}")
    print("\nFleet at hand-back:")
    for rid, state in report["robots"].items():
        print(f"  {rid} ({state['type']}): battery "
              f"{state['battery']}%, docked={state['docked']}")
    print(f"\nHand-back complete: {report['handback_complete']} "
          f"- station reopens: {report['reopens']}")
    return 0 if report["handback_complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
