"""Station rebuild robot fleet coordination (simulation-first).

Coordination layer for the Modernize and Mobilize station
rebuild program: assigns robots to stations, zones and night
windows, and enforces the safety interlocks drawn on the Fix
Map (Sheet S-110). It does not drive hardware - commercial
robots run on their manufacturers' controls with human
operators. This layer is the dispatcher and the rulebook:
nothing gets assigned anywhere the rules forbid, and the
station is not handed back until every robot is docked and a
human inspector has signed the walk-through.
"""
