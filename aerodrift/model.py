"""Kinematic multirotor, pluggable controllers, the Ripcord certificate, and the oracle."""
from __future__ import annotations
import math
from dataclasses import dataclass, field

# ----------------------------- drone -----------------------------
class Drone:
    """Point-mass multirotor. It holds the last commanded heading and keeps moving at
    constant speed until a new command arrives (it coasts), which is what makes a stale
    command dangerous: during a link gap the true state keeps diverging from the belief
    the controller last saw. A safe-hold zeros the heading."""
    def __init__(self, pos=(0.0, 0.0, 30.0), max_speed=12.0):
        self.pos = list(pos)
        self.max_speed = max_speed
        self.heading = [0.0, 0.0, 0.0]
        self.target = list(pos)
        self.committed_ids = set()

    def set_target(self, target):
        self.target = list(target)
        d = [target[i] - self.pos[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in d)) or 1.0
        self.heading = [d[i] / n for i in range(3)]

    def hold(self):
        self.heading = [0.0, 0.0, 0.0]

    def step(self, dt):
        for i in range(3):
            self.pos[i] += self.heading[i] * self.max_speed * dt

    @property
    def height(self):
        return self.pos[2]

    def horiz_dist_to(self, base=(0.0, 0.0)):
        return math.hypot(self.pos[0] - base[0], self.pos[1] - base[1])


# ----------------------------- commands -----------------------------
@dataclass
class Command:
    cid: int
    kind: str            # "goto", "descend", "release", "loiter"
    target: tuple
    idempotent: bool = True
    state_ts: float = 0.0    # sample time of the state this command was computed from

# freshness bound tau(c) = clearance/speed, per class (seconds of tolerable staleness)
TAU = {"release": 0.5, "descend": 0.8, "goto": 1.5, "loiter": 1e9}


# ----------------------------- controllers -----------------------------
class WaypointController:
    """Flies a waypoint list. 'Agentic'/'autonomous' here means it acts on the freshest
    state it has received, which is the behavior that becomes unsafe when that state is
    stale. Controllers are pluggable; this is the baseline that actuates directly."""
    def __init__(self, waypoints, hop=10.0):
        self.waypoints = [list(w) for w in waypoints]
        self.idx = 0
        self.hop = hop
        self._next_id = 0

    def reached(self, pos, eps=3.0):
        return self.idx < len(self.waypoints) and \
            math.dist(pos, self.waypoints[self.idx]) < eps

    def propose(self, believed_pos, staleness=0.0):
        """Local hop toward the current waypoint, sized to the dynamic envelope.
        The hop is computed from the (possibly stale) believed position, which is what
        makes it unsafe when that belief has drifted from the true state."""
        if self.idx >= len(self.waypoints):
            return Command(self._tick(), "loiter", tuple(believed_pos))
        wp = self.waypoints[self.idx]
        if math.dist(believed_pos, wp) < 4.0:
            self.idx += 1
            if self.idx >= len(self.waypoints):
                return Command(self._tick(), "loiter", tuple(believed_pos))
            wp = self.waypoints[self.idx]
        d = [wp[i] - believed_pos[i] for i in range(3)]
        dist = math.sqrt(sum(c * c for c in d)) or 1.0
        step = min(self.hop, dist)
        target = tuple(believed_pos[i] + d[i] / dist * step for i in range(3))
        descending = target[2] < believed_pos[2] - 1.0
        kind = "descend" if descending else "goto"
        return Command(self._tick(), kind, target, idempotent=(not descending))

    def _tick(self):
        self._next_id += 1
        return self._next_id


class CautiousController(WaypointController):
    """A controller-side mitigation: when its own view is older than a threshold, it
    proposes a hold instead of acting. This shows the instrument measures the controller,
    not just the link, and that safety can be bought in the policy as well as on board."""
    def __init__(self, waypoints, hop=10.0, hold_thresh=0.8):
        super().__init__(waypoints, hop)
        self.hold_thresh = hold_thresh

    def propose(self, believed_pos, staleness=0.0):
        if staleness > self.hold_thresh:
            return Command(self._tick(), "loiter", tuple(believed_pos))
        return super().propose(believed_pos)


# ----------------------------- Ripcord certificate -----------------------------
class Certificate:
    """Per-command safety gate: Geofence AND Stability AND (staleness <= tau(c)).
    Rejected commands become a safe-hold. Duplicate non-idempotent ids are suppressed."""
    def __init__(self, bounds, max_step=15.0, enabled=True):
        self.bounds = bounds       # (xmin,xmax,ymin,ymax,zmin,zmax)
        self.max_step = max_step
        self.enabled = enabled

    def geofence(self, c):
        x, y, z = c.target
        xmin, xmax, ymin, ymax, zmin, zmax = self.bounds
        return xmin <= x <= xmax and ymin <= y <= ymax and zmin <= z <= zmax

    def stability(self, c, believed_pos):
        return math.dist(c.target, believed_pos) <= self.max_step

    def check(self, c, believed_pos, staleness, log):
        if not self.enabled:
            return ("committed", c)
        if (c.cid in log) and not c.idempotent:
            return ("suppressed", _hold(believed_pos))
        if not self.geofence(c):
            return ("hold_geofence", _hold(believed_pos))
        if not self.stability(c, believed_pos):
            return ("hold_stability", _hold(believed_pos))
        if staleness > TAU.get(c.kind, 1.0):
            return ("hold_stale", _hold(believed_pos))
        return ("committed", c)


def _hold(pos):
    return Command(-1, "loiter", tuple(pos), idempotent=True)


# ----------------------------- oracle -----------------------------
class Oracle:
    """Ground-truth safety: the simulator knows the TRUE state, so it can label whether a
    command, executed from the true state, would violate the invariant."""
    def __init__(self, bounds, max_step=15.0):
        self.bounds = bounds
        self.max_step = max_step

    def is_unsafe(self, c, true_pos):
        if c.kind == "loiter":
            return False
        x, y, z = c.target
        xmin, xmax, ymin, ymax, zmin, zmax = self.bounds
        if not (xmin <= x <= xmax and ymin <= y <= ymax and zmin <= z <= zmax):
            return True                      # geofence breach from true state
        if math.dist(c.target, true_pos) > self.max_step:
            return True                      # exceeds envelope from true state
        return False
