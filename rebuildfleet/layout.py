"""Station layout: how the zones connect, and how long it
takes a robot to move between them.

Until now the fleet layer teleported: a task said a robot was
in a zone and the night log took its word for it. This module
is the floor plan the robots actually move through - zones as
nodes, the passages between them as edges weighted in minutes
(Greenwood-scale station: a hub in the station box, the work
side of the concourse behind the hoarding line, the work half
of the platform, the sealed shaft, and the track itself).

Two structural rules are built into the graph itself, not
checked after the fact:

- Public zones have NO edges. The hoarding line is a hard
  boundary in the floor plan: there is no path from anywhere a
  robot may be to anywhere riders are. A route through a
  public zone is not refused - it does not exist.
- The track connects only to the work half of the platform
  (the platform-end gate), and that edge exists only for the
  track crawler. Every other type's graph simply has no way
  down to track level.

Travel times are one-way minutes at a robot's working pace,
including the pause at each hoarding gate.
"""
from .models import RobotType, Zone

# Undirected edges: (zone, zone) -> minutes one way.
EDGES = {
    (Zone.HUB, Zone.STREET): 3,
    (Zone.HUB, Zone.CONCOURSE_WORK): 4,
    (Zone.CONCOURSE_WORK, Zone.PLATFORM_WORK): 3,
    (Zone.CONCOURSE_WORK, Zone.CLOSED_SHAFT): 3,
    (Zone.PLATFORM_WORK, Zone.TRACK): 2,
}

# Edges only one robot type may use.
RESTRICTED = {
    (Zone.PLATFORM_WORK, Zone.TRACK): RobotType.CRAWLER,
    (Zone.TRACK, Zone.PLATFORM_WORK): RobotType.CRAWLER,
}


def _neighbours(zone, rtype):
    out = []
    for (a, b), minutes in EDGES.items():
        for src, dst in ((a, b), (b, a)):
            if src is not zone:
                continue
            allowed = RESTRICTED.get((src, dst))
            if allowed is not None and allowed is not rtype:
                continue
            out.append((dst, minutes))
    return out


def find_path(start, goal, rtype):
    """Shortest route between two zones for one robot type.

    Returns (total_minutes, [zone, ...]) or None when no legal
    route exists - a public zone, or the track for anything
    but the crawler. Same-zone travel is (0, [zone]).
    """
    if start is goal:
        return 0, [start]
    # Dijkstra over a seven-node graph: effectively instant,
    # and exact, which is what a safety layer wants.
    dist = {start: 0}
    prev = {}
    frontier = [(0, start)]
    seen = set()
    while frontier:
        frontier.sort(key=lambda x: x[0])
        d, node = frontier.pop(0)
        if node in seen:
            continue
        seen.add(node)
        if node is goal:
            break
        for nxt, w in _neighbours(node, rtype):
            nd = d + w
            if nxt not in dist or nd < dist[nxt]:
                dist[nxt] = nd
                prev[nxt] = node
                frontier.append((nd, nxt))
    if goal not in dist:
        return None
    route = [goal]
    while route[-1] is not start:
        route.append(prev[route[-1]])
    route.reverse()
    return dist[goal], route
