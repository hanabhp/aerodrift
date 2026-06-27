"""Named technology profiles for the command-and-control (CNPC) link.

Each profile is an illustrative parameter set grounded in published KPIs, not a downloaded
trace: 3GPP puts C2 at 60-100 Kbps, 10^-3 PER, ~50 ms latency, >99.99% reliability. The
numbers below capture each technology's characteristic latency, base loss, and the bursty
outages (cellular handovers, satellite handoffs, Wi-Fi range cliffs, LoRa interference)
that actually drive control-staleness. Swap in a real trace via channel.TraceChannel.

Sources: 3GPP TR 36.777; Zeng et al., Accessing From the Sky (Proc. IEEE 2019);
5G-connected drone measurements; ExpressLRS/LoRa packet-rate ranges.
"""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class TechProfile:
    name: str
    base_delay: float      # one-way C2 latency (s)
    jitter: float          # added uniform jitter (s)
    loss_good: float       # base packet loss outside an outage
    mean_outage_s: float   # mean duration of an outage (handover/blockage), s
    outage_frac: float     # steady-state fraction of time in outage
    max_range_m: float     # horizontal range beyond which the link drops to 0
    rate_kbps: float       # nominal C2 rate (informational; 3GPP C2 is 60-100 Kbps)
    note: str = ""

# Illustrative profiles parameterized from published KPIs.
PROFILES = {
    "5g_nr": TechProfile(
        "5G NR", base_delay=0.020, jitter=0.010, loss_good=0.005,
        mean_outage_s=0.6, outage_frac=0.03, max_range_m=8000, rate_kbps=100,
        note="low latency; danger is handover outages of a few hundred ms"),
    "lte": TechProfile(
        "LTE", base_delay=0.050, jitter=0.015, loss_good=0.010,
        mean_outage_s=1.0, outage_frac=0.04, max_range_m=10000, rate_kbps=100,
        note="3GPP C2 reference ~50 ms; longer handover gaps than 5G"),
    "lora": TechProfile(
        "LoRa/ELRS", base_delay=0.100, jitter=0.030, loss_good=0.030,
        mean_outage_s=0.4, outage_frac=0.06, max_range_m=15000, rate_kbps=20,
        note="long range, low rate; higher latency and frequent short fades"),
    "wifi": TechProfile(
        "Wi-Fi", base_delay=0.010, jitter=0.008, loss_good=0.010,
        mean_outage_s=0.3, outage_frac=0.02, max_range_m=400, rate_kbps=100,
        note="low latency but a hard range cliff at ~400 m"),
    "satcom_leo": TechProfile(
        "SATCOM-LEO", base_delay=0.080, jitter=0.025, loss_good=0.010,
        mean_outage_s=1.5, outage_frac=0.05, max_range_m=1e9, rate_kbps=100,
        note="global reach; periodic multi-second satellite-handoff gaps"),
    "telem_900": TechProfile(
        "Telemetry 900MHz", base_delay=0.050, jitter=0.020, loss_good=0.020,
        mean_outage_s=0.5, outage_frac=0.03, max_range_m=20000, rate_kbps=10,
        note="very long range, low rate, graceful degradation (MAVLink/SiK)"),
}

def get(name):
    return PROFILES[name]
