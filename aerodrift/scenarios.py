"""Realistic mission and environment presets.

Missions are grounded in the 3GPP UAV application set (Zeng et al., Proc. IEEE 2019):
delivery, infrastructure inspection, surveillance, fleet/swarm, agriculture, search-and-
rescue. Environments modulate the link on top of a technology profile: urban canyon adds
frequent handovers and blockage, rural adds coverage gaps, disaster adds tower outages,
offshore forces long-range and sparse coverage.
"""
from __future__ import annotations
from dataclasses import dataclass

# ----------------------------- missions -----------------------------
@dataclass(frozen=True)
class Mission:
    name: str
    waypoints: tuple
    t_max: float
    note: str = ""

MISSIONS = {
    # delivery: out to a doorstep, the descend-to-release is the safety-critical action.
    "delivery": Mission(
        "Delivery", ((200, 0, 40), (350, 120, 40), (350, 120, 8), (350, 120, 40), (0, 0, 40)),
        t_max=140, note="urban/suburban; descend-to-release is the hazardous actuation"),
    # inspection: a long linear corridor (pipeline/power line) with a low pass at a tower.
    "inspection": Mission(
        "Inspection corridor", ((400, 0, 45), (800, 0, 45), (800, 0, 18), (1200, 0, 45), (0, 0, 45)),
        t_max=260, note="linear corridor, hundreds of meters, sparse rural coverage"),
    # search-and-rescue: a lawnmower scan, flown in a degraded network.
    "sar": Mission(
        "Search and rescue", ((300, 0, 50), (300, 200, 50), (0, 200, 50), (0, 400, 50), (300, 400, 50), (0, 0, 50)),
        t_max=220, note="wide-area scan over a disaster-degraded network"),
    # swarm/fleet: tight, fast pattern with a hard latency budget (~100 ms).
    "swarm": Mission(
        "Fleet/swarm", ((80, 0, 40), (80, 80, 40), (0, 80, 40), (0, 0, 40), (80, 80, 40), (0, 0, 40)),
        t_max=90, note="tight coordination, ~100 ms latency budget"),
    # agriculture: large-area survey lawnmower.
    "agriculture": Mission(
        "Agriculture survey", ((250, 0, 35), (250, 150, 35), (0, 150, 35), (0, 300, 35), (250, 300, 35), (0, 0, 35)),
        t_max=200, note="large rural field, coverage-limited"),
}

# ----------------------------- environments -----------------------------
@dataclass(frozen=True)
class Environment:
    name: str
    delay_mult: float        # latency multiplier
    loss_add: float          # added base loss
    outage_freq_mult: float  # multiplies outage frequency (outage_frac)
    outage_len_mult: float   # multiplies mean outage duration
    range_mult: float        # multiplies the technology range (coverage)
    note: str = ""

ENVIRONMENTS = {
    "open": Environment("Open sky", 1.0, 0.0, 1.0, 1.0, 1.0, "baseline LOS"),
    "urban": Environment("Urban canyon", 1.2, 0.01, 2.5, 1.0, 0.7,
                         "frequent handovers, blockage, spectrum contention"),
    "rural": Environment("Rural/remote", 1.1, 0.0, 1.3, 1.8, 1.2,
                         "coverage gaps, longer outages, single-tower dependence"),
    "disaster": Environment("Disaster zone", 1.3, 0.02, 1.5, 3.0, 0.6,
                            "damaged/overloaded towers, long blackouts"),
    "offshore": Environment("Offshore/wilderness", 1.2, 0.0, 1.2, 2.5, 0.4,
                            "sparse coverage, SATCOM territory"),
}

def apply_environment(profile, env):
    """Return a new TechProfile with the environment's modulation applied."""
    from dataclasses import replace
    return replace(
        profile,
        base_delay=profile.base_delay * env.delay_mult,
        loss_good=min(0.9, profile.loss_good + env.loss_add),
        outage_frac=min(0.85, profile.outage_frac * env.outage_freq_mult),
        mean_outage_s=profile.mean_outage_s * env.outage_len_mult,
        max_range_m=profile.max_range_m * env.range_mult,
    )
