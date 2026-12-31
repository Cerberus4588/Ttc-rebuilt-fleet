"""Fleet models: robots, zones, stations, tasks.

Robot codes extend the Fix Map numbering (S-110): R0 is the
hub itself, R1 survey, R2 material mule, R3 scrub, R4 track
crawler; R5 demolition arm and R6 concrete scanner complete
the six-type fleet shown on the Rebuild Site Map.
"""
from dataclasses import dataclass, field
from enum import Enum


class RobotType(Enum):
    SURVEY = "R1"      # laser scanning / survey
    MULE = "R2"        # autonomous material cart (AMR)
    SCRUB = "R3"       # scrub + dust suppression
    CRAWLER = "R4"     # track crawler (possession only)
    DEMOLITION = "R5"  # remote demolition arm (Brokk-type)
    SCANNER = "R6"     # concrete / rebar scanner (GPR)

    @property
    def code(self):
        return self.value

    @property
    def drain_per_hour(self):
        """Battery points used per hour of work, by type."""
        return {
            RobotType.SURVEY: 8.0,
            RobotType.MULE: 12.0,
            RobotType.SCRUB: 9.0,
            RobotType.CRAWLER: 14.0,
            RobotType.DEMOLITION: 15.0,
            RobotType.SCANNER: 10.0,
        }[self]

    @property
    def transit_drain_per_hour(self):
        """Battery points per hour while travelling between
        zones: half the working drain - moving, not working,
        but not free either. A plan that ignores the cost of
        getting there overstates every robot's night."""
        return self.drain_per_hour * 0.5


class Zone(Enum):
    HUB = "hub"                        # robotics hub + charging
    STREET = "street"                  # staging compound
    CONCOURSE_WORK = "concourse_work"  # hoarded work side
    CONCOURSE_PUBLIC = "concourse_public"
    PLATFORM_WORK = "platform_work"    # hoarded platform half
    PLATFORM_PUBLIC = "platform_public"  # the half still running
    CLOSED_SHAFT = "closed_shaft"      # sealed demolition zone
    TRACK = "track"                    # track level


# Zones riders occupy while the station is open. No robot works
# here during service hours - the public half stays human-only.
PUBLIC_ZONES = {Zone.CONCOURSE_PUBLIC, Zone.PLATFORM_PUBLIC}

# Zones where work happens behind the hoarding line.
WORK_ZONES = {Zone.CONCOURSE_WORK, Zone.PLATFORM_WORK,
              Zone.CLOSED_SHAFT, Zone.STREET}


@dataclass
class Robot:
    robot_id: str
    rtype: RobotType
    battery: float = 100.0  # percent
    docked: bool = True

    def battery_after(self, minutes):
        return self.battery - self.rtype.drain_per_hour * minutes / 60.0


@dataclass
class StationNight:
    """One station for one night. Times are minutes from
    midnight, with post-midnight times counted past 1440
    (01:30 = 1530) so an evening start and a 05:30 hand-back
    sit on one timeline."""
    station: str
    possession_start: int = 1530  # 01:30
    possession_end: int = 1770    # 05:30, first train
    recall_at: int = 1740         # 05:00 - all robots head home

    def in_possession(self, minute):
        return self.possession_start <= minute < self.possession_end


@dataclass
class Task:
    """One robot assignment: where, doing what, when, how long."""
    robot: Robot
    zone: Zone
    label: str
    start: int          # minutes from midnight
    minutes: int        # duration
    operator: str = ""  # named human operator, where required
    zone_sealed: bool = False

    @property
    def end(self):
        return self.start + self.minutes
