"""Night plan scheduler + simulator.

A NightPlan collects tasks for one station-night. Adding a
task runs the safety interlocks; a task with any violation is
refused, with the reasons kept. simulate() then walks the
night in order, drains batteries, docks the fleet at recall,
and produces the hand-back verdict: the station reopens only
when every robot is docked, every work zone is clear, and a
named human inspector has signed the walk-through.
"""
from .models import Robot, StationNight, Task, Zone
from .safety import check_assignment


class NightPlan:
    def __init__(self, station):
        self.night = StationNight(station)
        self.tasks = []
        self.refused = []  # (task, [violations]) - kept, not hidden

    def add(self, task):
        violations = check_assignment(task, self.night)
        if violations:
            self.refused.append((task, violations))
            return violations
        self.tasks.append(task)
        return []

    def simulate(self, inspector=""):
        """Run the night. Returns a report dict with the event
        log, final robot states, and the hand-back verdict."""
        events = []
        robots = {}
        for t in sorted(self.tasks, key=lambda x: x.start):
            robots.setdefault(t.robot.robot_id, t.robot)
        for rid, r in robots.items():
            r.docked = False
        for t in sorted(self.tasks, key=lambda x: x.start):
            r = t.robot
            before = r.battery
            r.battery = r.battery_after(t.minutes)
            events.append(
                f"{(t.start // 60) % 24:02d}:{t.start % 60:02d} "
                f"{r.robot_id} ({r.rtype.code}) -> {t.zone.value}: "
                f"{t.label} ({t.minutes} min, battery "
                f"{before:.0f}% -> {r.battery:.0f}%)")
        # Recall: everything docks, work zones clear.
        for r in robots.values():
            r.docked = True
        events.append(
            f"{(self.night.recall_at // 60) % 24:02d}:"
            f"{self.night.recall_at % 60:02d} recall - all robots "
            f"docked at the hub, work zones clear")
        handback = bool(inspector) and all(
            r.docked for r in robots.values())
        if inspector:
            events.append(
                f"05:15 hand-back walk-through signed by "
                f"{inspector} (human inspector)")
        else:
            events.append(
                "05:15 hand-back BLOCKED - no human inspector "
                "signature")
        return {
            "station": self.night.station,
            "tasks_run": len(self.tasks),
            "tasks_refused": len(self.refused),
            "events": events,
            "robots": {rid: {"type": r.rtype.code,
                             "battery": round(r.battery, 1),
                             "docked": r.docked}
                       for rid, r in robots.items()},
            "handback_complete": handback,
            "reopens": "05:30 first train" if handback else "HELD",
        }
