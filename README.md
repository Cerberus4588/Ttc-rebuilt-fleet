# TTC Station Rebuild — Robot Fleet Coordination

Simulation-first fleet coordination for the Modernize and
Mobilize TTC Stations rebuild program (Kezington Hall).
Built December 23, 2026.

## What this is

The dispatcher and the rulebook for the six-type robot fleet
drawn on the Fix Map (Sheet S-110) and the Rebuild Site Map:

- **R1** survey / laser scan
- **R2** material mule (autonomous cart)
- **R3** scrub + dust suppression
- **R4** track crawler (possession only)
- **R5** demolition arm (Brokk-type, remote-operated)
- **R6** concrete / rebar scanner (GPR)

It assigns robots to stations, zones and night windows, and
enforces the safety interlocks. It does **not** drive
hardware: commercial robots run on their manufacturers'
controls with human operators. This layer decides what is
allowed to be asked of them, and proves the night before
anyone is on site.

## The interlocks (rebuildfleet/safety.py)

1. No robot ever works in a public zone — riders are there.
2. The track crawler only works on the track, and only
   inside the 01:30–05:30 possession.
3. Nothing but the crawler enters the track zone.
4. Demolition only in a sealed closed zone, only in the
   possession, only with a named human operator. No
   autonomous demolition, ever.
5. Closed/track zones are possession-only for every robot.
6. Nothing runs past the 05:00 recall — the fleet docks.
7. Battery reserve: no task may leave a robot under 20%.

Hand-back gate: the station reopens only when every robot
is docked, work zones are clear, and a named human inspector
has signed the walk-through. No signature, no first train.

## Run it

```
python simulate_night.py Greenwood
```

Builds the standard night (evening survey/scanning behind
hoarding, possession demolition + crawler + mule + scrub,
05:00 recall, 05:15 human sign-off), including one
deliberately illegal order to show the interlocks refusing
it — a plan that cannot refuse a bad order is not a safety
system.

The robots MOVE through a station layout (`rebuildfleet/
layout.py`): zones are nodes, the passages between them are
edges weighted in travel minutes, and a robot must actually
get to each task — travel time, transit battery drain, and
the trip home at recall are all simulated. Public zones have
no edges at all: there is no route through the riders' half
of the station, and only the track crawler has a route down
to the track. A task a robot cannot reach in time is flagged
late in the log, and a fleet that is not physically docked
by the 05:15 walk-through holds the station closed.

## Tests

```
python -m pytest tests/ -q
```

18 tests: one per interlock, scheduler refusal handling,
the full-night simulation, the hand-back gate, and the
movement layer (public zones unreachable, crawler-only
route to the track, travel-time lateness, transit battery,
docking by the walk-through).
