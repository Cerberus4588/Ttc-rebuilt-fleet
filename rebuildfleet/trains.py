"""The train system the fleet works inside.

Until now the possession was just two clock times on the
night: 01:30 to 05:30. But the robots do not work inside a
clock - they work inside a railway, and the possession exists
because of two physical facts: the LAST train clears the
station, and the FIRST train is coming in the morning. This
module models the trains themselves, so the fleet layer can
be checked against train movements instead of times.

The model, kept deliberately plain:

- During service, trains pass the station every `headway`
  minutes, each pass occupying a minute at the platform.
- The last train clears at `last_train`; the first train of
  the morning arrives at `first_train` (05:30, the hand-back
  deadline the whole night is built around).
- A safety margin (`clear_margin`, 8 minutes) stands on both
  sides of the fleet's track work: the track is not the
  fleet's until the last train is that far gone, and any
  track occupation must end with the margin to spare before
  the first train - a crawler does not cut it fine against
  an approaching train.

The derived possession window - last train + margin to
first train - margin - is 01:30 to 05:22, which is where
the night's standing 01:30 possession start came from. The
clock was always the trains; now the code says so.
"""
from dataclasses import dataclass


@dataclass
class TrainService:
    last_train: int = 1522      # 01:22 - clears the station
    first_train: int = 1770     # 05:30 - the morning deadline
    headway: int = 5            # minutes between evening trains
    clear_margin: int = 8       # minutes of air around trains

    def passes_between(self, start, end):
        """Minutes at which a train passes the station inside
        [start, end): the evening service (every `headway`
        minutes up to and including the last train) and the
        first train of the morning. The possession between
        them is empty by definition - that emptiness is the
        whole point, and this function is how the code knows
        it rather than assumes it."""
        out = []
        t = (start // self.headway) * self.headway
        while t < end:
            if start <= t <= self.last_train:
                out.append(t)
            t += self.headway
        if start <= self.first_train < end:
            out.append(self.first_train)
        return sorted(set(out))

    def possession_window(self):
        """When the track belongs to the fleet: after the
        last train plus margin, until the first train minus
        margin."""
        return (self.last_train + self.clear_margin,
                self.first_train - self.clear_margin)

    def track_conflict(self, start, end):
        """The train that makes occupying the track over
        [start, end) unsafe, or None. A pass conflicts
        directly if it falls inside the occupation or within
        the clear margin after it ends - the margin before a
        start is not needed, because entering just after a
        train has passed is ordinary railway work. Outside
        the derived possession with no direct pass in range,
        the bounding train is reported: the last train for
        an early start, the first train for a late end."""
        for p in self.passes_between(start, end
                                     + self.clear_margin):
            if p >= start:
                return p
        lo, hi = self.possession_window()
        if start < lo:
            return self.last_train
        if end > hi:
            return self.first_train
        return None


DEFAULT_SERVICE = TrainService()
