# AeroDrift

A lightweight, hardware-free **measurement tool for the safety of UAV command-and-control
under link degradation**. Existing open UAV simulators (FlyNetSim, DroNS-3, DroneNet-Sim)
integrate flight and network to study throughput, coverage, and video. AeroDrift instead
makes **control safety** the first-class output: how often an autonomous or agentic
controller commits an *unsafe* command as loss, delay, and blackouts vary, and where the
safety-versus-mission-completion frontier sits.

Built on **SimPy**: the link, command delivery, acks, retries, and blackouts are discrete
events; the multirotor kinematics are a fixed-timestep process. Deterministic under a seed.

## Why it is different
- Output is safety, not throughput: unsafe-command rate, staleness distribution,
  safety-latency, blackout exposure, mission completion.
- The dangerous quantity is **staleness** (age of the controller's view), and the tool
  shows that bursty outages, not mean loss, are what drive unsafe commands.
- Pluggable controller and a built-in on-board safety certificate (Ripcord) as one
  evaluated mitigation. Bring your own controller or channel trace.

## Install
```
pip install -e .
```

## Quick start
```python
from aerodrift import Config, run_one
print(run_one(Config(seed=1, loss_override=0.2, certificate=False)))
print(run_one(Config(seed=1, loss_override=0.2, certificate=True)))
```

## Reproduce the measurement study
```
python examples/run_sweep.py     # writes figures/*.csv and figures/*.png
```

## Components
- `channel.py`  3GPP TR 36.777-inspired aerial path loss + a Gilbert-Elliott bursty-loss
  (outage) model; `TraceChannel` ingests real measurement traces.
- `model.py`    kinematic multirotor (coasts on last heading), pluggable waypoint
  controller, the Ripcord certificate, and a ground-truth oracle.
- `sim.py`      the SimPy engine and the metrics collector.
- `sweep.py`    loss and blackout sweeps -> CSV with 95% CIs.
- `plots.py`    the measurement figures.

## Honesty
Every number comes from this simulator, whose model and parameters are stated here and in
the paper. The channel is a documented model parameterized from published aerial-LTE
values, not a downloaded dataset; supply your own trace via `TraceChannel` for field data.

## Note on naming
`aerodrift` is a working name; rename freely.

## Technology profiles
Pick a real C2 technology and get its characteristic latency, base loss, and bursty
outages (handovers, range cliffs, satellite handoffs):
```python
from aerodrift import Config, run_one, get_profile
run_one(Config(seed=1, profile=get_profile("5g_nr"), certificate=False))
```
Profiles: `5g_nr`, `lte`, `lora`, `wifi`, `satcom_leo`, `telem_900`. Parameters are
illustrative, grounded in published KPIs (3GPP TR 36.777; Zeng et al., Proc. IEEE 2019);
swap in a real trace via `channel.TraceChannel`.

## Compare technologies for a mission's safety
```
python -c "from aerodrift.sweep import compare_technologies; compare_technologies()"
python -c "from aerodrift.plots import plot_compare_tech, plot_compare_completion; plot_compare_tech(); plot_compare_completion()"
```
On a beyond-line-of-sight mission this ranks the radios by safety: 5G is safest, SATCOM
shows the most unsafe commands from long handoff gaps, and Wi-Fi fails outright past its
range cliff. See `docs/comparison.md` for positioning against ns-3 and other simulators.

## Real scenarios: missions x environments
```python
from aerodrift import Config, run_one, get_profile, MISSIONS, ENVIRONMENTS, apply_environment
m = MISSIONS["delivery"]; pr = apply_environment(get_profile("lte"), ENVIRONMENTS["disaster"])
run_one(Config(seed=1, profile=pr, waypoints=m.waypoints, t_max=m.t_max, certificate=False))
```
Missions: delivery (descend-to-release hazard), inspection corridor, search-and-rescue,
fleet/swarm, agriculture. Environments: open, urban canyon, rural, disaster, offshore.

## Multi-link failover (the operator question)
```python
run_one(Config(seed=1, profile=get_profile("5g_nr"),
               backup_profile=get_profile("satcom_leo"), failover_s=0.5, certificate=False))
```
The failover sweep answers "how fast must failover be to stay safe": under ~1s the dual
link holds unsafe commands at zero; a 4s failover is no better than a single link.
