# AeroDrift versus existing UAV simulators

AeroDrift is not a replacement for ns-3 or the flight-plus-network co-simulators. It
answers a different question. The tools below measure the link (throughput, coverage,
interference) or the flight (dynamics, vision); AeroDrift measures whether the **control
loop stays safe** on top of a degraded link, which none of them report.

## Feature matrix

| capability | ns-3 (raw) | FlyNetSim | DroNS-3 | DroneNet-Sim | RF-SITL | AirSim / Gazebo | **AeroDrift** |
|---|---|---|---|---|---|---|---|
| engine | DES (C++) | ns-3 + ArduPilot | ns-3 + ArduPilot | trace + ns-3 | channel emulator | game/physics engine | **SimPy (Python)** |
| models PHY/MAC, throughput | yes | yes | yes | partial | yes (RF) | no | **no (by design)** |
| flight dynamics | no | SITL | SITL | partial | swarm | high-fidelity | **kinematic** |
| first-class output | packets/throughput | throughput | throughput | video QoE | channel | trajectory/vision | **control safety** |
| unsafe-command rate | no | no | no | no | no | no | **yes** |
| staleness distribution | no | no | no | no | no | no | **yes** |
| safety-latency | no | no | no | no | no | no | **yes** |
| bursty outage / handover model | manual | manual | manual | trace | yes | no | **built-in** |
| named technology profiles (5G/LTE/LoRa/Wi-Fi/SAT) | no | no | no | no | no | no | **yes** |
| pluggable agentic controller | no | partial | partial | no | no | partial | **yes** |
| built-in safety mitigation to evaluate | no | no | no | no | no | no | **yes (certificate)** |
| hardware-free, pure-Python install | no | no | no | partial | no | no | **yes** |
| setup weight | heavy | heavy | medium | medium | medium | heavy | **light** |

## What it would take to get AeroDrift's result in ns-3

To measure an unsafe-command rate versus link technology the ns-3 way, a researcher would
wire ns-3 to ArduPilot or PX4 SITL (as FlyNetSim and DroNS-3 do), then build three things
those stacks do not provide: a staleness clock that tags every control decision with the
age of the state it used, a ground-truth oracle that labels each committed command against
the true simulator state, and a controller harness that an agent can drive. That is weeks
of integration for a measurement AeroDrift produces in one command, at the cost of PHY and
MAC fidelity that AeroDrift deliberately abstracts away.

## How they compose

The honest pairing is to use ns-3 or a measurement campaign to characterize a link's loss,
delay, and outage behavior, export that as a trace, and feed it to AeroDrift through
`channel.TraceChannel` to get the control-safety verdict. ns-3 says how the link behaves;
AeroDrift says whether the autonomy on top of it stays safe.

## Sources

3GPP TR 36.777; Zeng et al., Accessing From the Sky (Proc. IEEE 2019); the 2024 survey of
UAV network simulators (Jiang et al., Int. J. Commun. Syst.) which notes the field lacks a
unified, accessible tool; FlyNetSim (MSWiM 2018); DroNS-3 (DroNet 2023); DroneNet-Sim
(DroNet 2020); RF-SITL (WoWMoM 2022).
