"""Night plan scheduler + simulator.

A NightPlan collects tasks for one station-night. Adding a
task runs the safety interlocks; a task with any violation is
refused, with the reasons kept. simulate() then runs the
night WITH MOVEMENT: every robot starts docked at the hub,
travels through the station layout (rebuildfleet.layout) to
each task, works it, and travels back to the dock at the
05:00 recall. Travel takes time and battery, a robot that
cannot reach a task by its start is flagged late in the log,
and the hand-back verdict requires every robot physically
docked by the 05:15 walk-through - not just marked docked.
"""
from .layout import find_path
from .models import Robot, StationNight, Task, Zone
from .safety import check_assignment
from .trains import DEFAULT_SERVICE

WALKTHROUGH_AT = 1755  # 05:15 - hand-back walk-through


def _fmt(minute):
    return f"{(minute // 60) % 24:02d}:{minute % 60:02d}"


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

    def _move(self, robot, from_zone, to_zone, earliest, events,
              track):
        """Move one robot through the layout. Returns
        (arrival_minute, travel_minutes) or None when no legal
        route exists. Appends the movement lines to the log and
        the robot's track, and drains transit battery."""
        found = find_path(from_zone, to_zone, robot.rtype)
        if found is None:
            return None
        minutes, route = found
        depart = earliest
        arrive = depart + minutes
        if minutes:
            before = robot.battery
            robot.battery -= (robot.rtype.transit_drain_per_hour
                              * minutes / 60.0)
            via = " -> ".join(z.value for z in route)
            events.append((depart,
                f"{_fmt(depart)} {robot.robot_id} "
                f"({robot.rtype.code}) travels {via} "
                f"({minutes} min, battery {before:.0f}% -> "
                f"{robot.battery:.0f}%)"))
            track.append((depart, arrive, "transit", via))
        return arrive, minutes

    def simulate(self, inspector=""):
        """Run the night, movement included. Returns a report
        dict with the event log, per-robot movement tracks,
        final robot states, and the hand-back verdict."""
        events = []
        tracks = {}
        robots = {}
        # The frame the whole night hangs on: the trains.
        svc = DEFAULT_SERVICE
        poss_lo, poss_hi = svc.possession_window()
        events.append((svc.last_train,
                       f"{_fmt(svc.last_train)} last train "
                       f"clears the station"))
        events.append((poss_lo,
                       f"{_fmt(poss_lo)} possession opens - "
                       f"the track is the fleet's until "
                       f"{_fmt(poss_hi)}"))
        events.append((poss_hi,
                       f"{_fmt(poss_hi)} the track must be "
                       f"clear - first train at "
                       f"{_fmt(svc.first_train)}"))
        for t in sorted(self.tasks, key=lambda x: x.start):
            robots.setdefault(t.robot.robot_id, t.robot)
        state = {}  # rid -> {"zone": Zone, "free_at": int}
        for rid, r in robots.items():
            r.docked = False
            tracks[rid] = [(0, 0, "docked", Zone.HUB.value)]
            state[rid] = {"zone": Zone.HUB, "free_at": 0}

        late = []    # ran, but travel made it start late
        failed = []  # could not run at all - no legal route
        for t in sorted(self.tasks, key=lambda x: x.start):
            r = t.robot
            st = state[r.robot_id]
            found = find_path(st["zone"], t.zone, r.rtype)
            if found is None:
                events.append((t.start,
                    f"{_fmt(t.start)} {r.robot_id} "
                    f"({r.rtype.code}) CANNOT REACH "
                    f"{t.zone.value} - no legal route from "
                    f"{st['zone'].value}; task cannot run"))
                failed.append((r.robot_id, t.label))
                continue
            travel, _route = found
            depart = max(st["free_at"], t.start - travel)
            moved = self._move(r, st["zone"], t.zone, depart,
                               events, tracks[r.robot_id])
            arrive, _ = moved
            start = max(t.start, arrive)
            if arrive > t.start:
                events.append((arrive,
                    f"{_fmt(arrive)} {r.robot_id} arrives "
                    f"{arrive - t.start} min LATE for: "
                    f"{t.label}"))
                late.append((r.robot_id, t.label))
            before = r.battery
            r.battery = r.battery_after(t.minutes)
            events.append((start,
                f"{_fmt(start)} {r.robot_id} ({r.rtype.code}) "
                f"at {t.zone.value}: {t.label} "
                f"({t.minutes} min, battery {before:.0f}% -> "
                f"{r.battery:.0f}%)"))
            tracks[r.robot_id].append(
                (start, start + t.minutes, "working", t.label))
            st["zone"] = t.zone
            st["free_at"] = start + t.minutes

        # Recall at 05:00: every robot travels home from
        # wherever it ended its last task. A robot leaving
        # the track clears it on the climb to the platform -
        # that minute is recorded against the first train.
        docked_at = {}
        track_clear_at = None
        for rid, r in robots.items():
            st = state[rid]
            depart = max(self.night.recall_at, st["free_at"])
            if st["zone"] is Zone.TRACK:
                climb, _r = find_path(Zone.TRACK,
                                      Zone.PLATFORM_WORK,
                                      r.rtype)
                track_clear_at = depart + climb
            moved = self._move(r, st["zone"], Zone.HUB, depart,
                               events, tracks[rid])
            if moved is None:
                docked_at[rid] = None
                continue
            arrive, _ = moved
            r.docked = arrive <= WALKTHROUGH_AT
            docked_at[rid] = arrive
            tracks[rid].append((arrive, arrive, "docked",
                                Zone.HUB.value))
        events.append((self.night.recall_at,
            f"{_fmt(self.night.recall_at)} recall - fleet "
            f"travelling back to the hub"))
        handback = (bool(inspector) and not late and not failed
                    and (track_clear_at is None
                         or track_clear_at <= poss_hi)
                    and all(
                        docked_at.get(rid) is not None
                        and docked_at[rid] <= WALKTHROUGH_AT
                        for rid in robots))
        if not inspector:
            events.append((WALKTHROUGH_AT,
                "05:15 hand-back BLOCKED - no human inspector "
                "signature"))
        elif handback:
            events.append((WALKTHROUGH_AT,
                f"05:15 hand-back walk-through signed by "
                f"{inspector} (human inspector) - every robot "
                f"docked, every work zone clear"))
        else:
            events.append((WALKTHROUGH_AT,
                "05:15 hand-back BLOCKED - fleet not fully "
                "docked, a task ran late, or the track was "
                "not clear ahead of the first train; the "
                "station does not reopen on a promise"))
        events = [text for _m, text in
                  sorted(events, key=lambda e: e[0])]
        return {
            "station": self.night.station,
            "tasks_run": len(self.tasks) - len(failed),
            "tasks_refused": len(self.refused),
            "late": late,
            "unreachable": failed,
            "trains": {"last_train": svc.last_train,
                       "first_train": svc.first_train,
                       "possession": (poss_lo, poss_hi),
                       "track_clear_at": track_clear_at},
            "events": events,
            "tracks": tracks,
            "robots": {rid: {"type": r.rtype.code,
                             "battery": round(r.battery, 1),
                             "docked": r.docked,
                             "docked_at": docked_at.get(rid)}
                       for rid, r in robots.items()},
            "handback_complete": handback,
            "reopens": "05:30 first train" if handback else "HELD",
        }
