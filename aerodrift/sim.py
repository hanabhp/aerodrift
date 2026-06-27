"""SimPy engine: continuous kinematics as a fixed-dt process, the link and control loop
as event processes. Deterministic under a seed. Outputs safety metrics, not throughput.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np
import simpy

from .channel import AerialChannel, GilbertElliott
from .model import Drone, WaypointController, CautiousController, Certificate, Oracle, _hold


@dataclass
class Config:
    seed: int = 0
    t_max: float = 120.0
    dt: float = 0.05            # kinematics step
    state_dt: float = 0.10      # state uplink cadence
    ctrl_dt: float = 0.10       # control cadence
    base_delay: float = 0.06    # one-way link delay (s)
    jitter: float = 0.04
    loss_override: float | None = None   # if set, mean loss; bursty unless bursty=False
    bursty: bool = True                  # Gilbert-Elliott bursty loss
    profile: object = None               # primary profiles.TechProfile
    backup_profile: object = None        # optional backup link for failover
    failover_s: float = 0.5              # time to switch primary->backup
    blackouts: tuple = ()       # tuple of (start_s, end_s)
    bounds: tuple = None                 # geofence; if None, derived from waypoints
    max_step: float = 15.0
    certificate: bool = True
    cautious: bool = False               # use the staleness-aware controller
    record: bool = False                 # log per-step timeline for analysis/plots
    trace: object = None                 # a channel.TraceChannel for measured-trace replay
    waypoints: tuple = ((100, 0, 30), (100, 100, 30), (100, 100, 12), (0, 100, 30), (0, 0, 30))


@dataclass
class Metrics:
    staleness: list = field(default_factory=list)
    committed: int = 0
    unsafe: int = 0
    holds: int = 0
    true_holds: int = 0
    false_holds: int = 0
    double_exec: int = 0
    blackout_time: float = 0.0
    first_unsafe_t: float | None = None
    reached_all: bool = False
    sim_end: float = 0.0

    def summary(self):
        st = np.array(self.staleness) if self.staleness else np.array([0.0])
        return {
            "unsafe_cmd_pct": 100.0 * self.unsafe / max(1, self.committed),
            "double_exec": self.double_exec,
            "mean_staleness_s": float(st.mean()),
            "p95_staleness_s": float(np.percentile(st, 95)),
            "holds": self.holds,
            "false_hold_pct": 100.0 * self.false_holds / max(1, self.holds),
            "blackout_time_s": round(self.blackout_time, 2),
            "first_unsafe_t": self.first_unsafe_t,
            "mission_complete": self.reached_all,
            "committed": self.committed,
        }


def _bounds_from(waypoints, margin=90.0):
    xs = [w[0] for w in waypoints]; ys = [w[1] for w in waypoints]; zs = [w[2] for w in waypoints]
    return (min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin,
            0.0, max(zs) + margin)


def _in_blackout(t, blackouts):
    return any(a <= t < b for (a, b) in blackouts)


class Sim:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.rng = np.random.default_rng(cfg.seed)
        self.env = simpy.Environment()
        self.drone = Drone(pos=(0, 0, 30), max_speed=12.0)
        self.ctrl = (CautiousController(cfg.waypoints) if cfg.cautious
                     else WaypointController(cfg.waypoints))
        bounds = cfg.bounds if cfg.bounds is not None else _bounds_from(cfg.waypoints)
        self.bounds = bounds
        self.cert = Certificate(bounds, cfg.max_step, enabled=cfg.certificate)
        self.oracle = Oracle(bounds, cfg.max_step)
        self.m = Metrics()
        self.ge = GilbertElliott(rng=self.rng)
        self.base_delay = cfg.base_delay
        self.jitter = cfg.jitter
        self.max_range = 1e18
        if cfg.profile is not None:
            pr = cfg.profile
            self.base_delay = pr.base_delay
            self.jitter = pr.jitter
            self.max_range = pr.max_range_m
            self.ge.configure(pr.mean_outage_s, pr.outage_frac, pr.loss_good, cfg.state_dt)
        elif cfg.loss_override is not None and cfg.bursty:
            self.ge.scale_to_mean(cfg.loss_override)
        self.ge_backup = None
        self.backup_range = 1e18
        self.primary_down_since = None
        if cfg.backup_profile is not None:
            bp = cfg.backup_profile
            self.ge_backup = GilbertElliott(rng=self.rng)
            self.ge_backup.configure(bp.mean_outage_s, bp.outage_frac, bp.loss_good, cfg.state_dt)
            self.backup_range = bp.max_range_m
        self.last_rx = (0.0, list(self.drone.pos))   # (sample_time, believed_pos)
        self.log = set()
        self.last_good_apply = 0.0
        self.watchdog_tau = 1.5
        self.true_idx = 0
        self.timeline = []      # (t, true_horiz, believed_horiz, staleness)
        self.unsafe_times = []  # times unsafe commands were committed

    # ---- link helpers ----
    def _loss_prob(self):
        if _in_blackout(self.env.now, self.cfg.blackouts):
            return 1.0
        if self.cfg.trace is not None:
            return self.cfg.trace.loss_prob_at(self.env.now)   # measured-trace replay
        if self.drone.horiz_dist_to() > self.max_range:
            return 1.0                                  # out of range -> link down
        if self.cfg.profile is not None:
            if self.ge_backup is None:
                return self.ge.loss
            # multi-link: primary down -> failover gap -> backup carries
            primary_down = self.ge.bad or (self.drone.horiz_dist_to() > self.max_range)
            if not primary_down:
                self.primary_down_since = None
                return self.ge.loss
            if self.primary_down_since is None:
                self.primary_down_since = self.env.now
            if (self.env.now - self.primary_down_since) < self.cfg.failover_s:
                return 1.0                              # gap while switching
            backup_down = self.ge_backup.bad or (self.drone.horiz_dist_to() > self.backup_range)
            return 1.0 if backup_down else self.ge_backup.loss
        if self.cfg.loss_override is not None:
            return self.ge.loss if self.cfg.bursty else self.cfg.loss_override
        ch = AerialChannel()
        return ch.loss_prob(self.drone.height, self.drone.horiz_dist_to())

    def _delay(self):
        return self.base_delay + self.rng.random() * self.jitter

    def _send(self, payload_cb):
        """Drop with current loss prob; otherwise deliver after one-way delay."""
        if self.rng.random() < self._loss_prob():
            return
        self.env.process(self._deliver(self._delay(), payload_cb))

    def _deliver(self, delay, cb):
        yield self.env.timeout(delay)
        cb()

    # ---- processes ----
    def _kinematics(self):
        while True:
            self.drone.step(self.cfg.dt)
            yield self.env.timeout(self.cfg.dt)

    def _uplink(self):
        while True:
            self.ge.step()
            if self.ge_backup is not None:
                self.ge_backup.step()
            sample_t = self.env.now
            pos = list(self.drone.pos)
            self._send(lambda st=sample_t, p=pos: self._rx_state(st, p))
            yield self.env.timeout(self.cfg.state_dt)

    def _rx_state(self, sample_t, pos):
        if sample_t >= self.last_rx[0]:
            self.last_rx = (sample_t, pos)

    def _control(self):
        """Remote controller: propose from the freshest received state, tag it with the
        state's sample time, and send over the link. Gating happens on-board on arrival."""
        while True:
            staleness = self.env.now - self.last_rx[0]
            self.m.staleness.append(staleness)
            if self.cfg.record:
                import math as _m
                bx = _m.hypot(self.last_rx[1][0], self.last_rx[1][1])
                self.timeline.append((self.env.now, self.drone.horiz_dist_to(), bx, staleness))
            believed = self.last_rx[1]
            cmd = self.ctrl.propose(believed, staleness)
            cmd.state_ts = self.last_rx[0]
            self._send(lambda c=cmd: self._arrive(c))
            if self.rng.random() < self._loss_prob():       # lost ack -> duplicate
                self._send(lambda c=cmd: self._arrive(c, retry=True))
            yield self.env.timeout(self.cfg.ctrl_dt)

    def _arrive(self, c, retry=False):
        """On-board: the certificate gates the command using true own-state and staleness."""
        staleness = self.env.now - c.state_ts
        if self.cert.enabled:
            if retry and (c.cid in self.log) and not c.idempotent:
                return                                        # idempotent suppression
            decision, _ = self.cert.check(c, self.drone.pos, staleness, self.log)
            if decision != "committed":
                self.m.holds += 1
                if c.kind != "loiter" and self.oracle.is_unsafe(c, self.drone.pos):
                    self.m.true_holds += 1
                else:
                    self.m.false_holds += 1
                self.drone.hold()
                return
        else:
            if retry and not c.idempotent:
                self.m.double_exec += 1
        self.m.committed += 1
        self.log.add(c.cid)
        if c.kind != "loiter" and self.oracle.is_unsafe(c, self.drone.pos):
            self.m.unsafe += 1
            if self.cfg.record:
                self.unsafe_times.append(round(self.env.now,2))
            if self.m.first_unsafe_t is None:
                self.m.first_unsafe_t = round(self.env.now, 2)
        self.drone.set_target(c.target)
        self.last_good_apply = self.env.now

    def _watchdog(self):
        """On-board safe-hold when the last admitted command goes stale (covers blackouts)."""
        holding = False
        while True:
            stale = (self.env.now - self.last_good_apply) > self.watchdog_tau
            if self.cert.enabled and stale:
                self.drone.hold()
                if not holding:
                    self.m.holds += 1            # edge-triggered: one per hold episode
                    holding = True
            else:
                holding = False
            yield self.env.timeout(self.cfg.dt)

    def _blackout_accounting(self):
        while True:
            if _in_blackout(self.env.now, self.cfg.blackouts):
                self.m.blackout_time += self.cfg.dt
            yield self.env.timeout(self.cfg.dt)

    def _mission_watch(self):
        wps = self.cfg.waypoints
        while True:
            if self.true_idx < len(wps) and math.dist(self.drone.pos, wps[self.true_idx]) < 6.0:
                self.true_idx += 1
            if self.true_idx >= len(wps):
                self.m.reached_all = True
                return
            yield self.env.timeout(self.cfg.dt)

    def run(self):
        self.env.process(self._kinematics())
        self.env.process(self._uplink())
        self.env.process(self._control())
        self.env.process(self._watchdog())
        self.env.process(self._blackout_accounting())
        self.env.process(self._mission_watch())
        self.env.run(until=self.cfg.t_max)
        self.m.sim_end = self.env.now
        return self.m


def run_one(cfg: Config) -> dict:
    return Sim(cfg).run().summary()
