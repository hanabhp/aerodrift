"""Run measurement sweeps and write a tidy CSV. Deterministic per (config, seed)."""
from __future__ import annotations
import csv
import statistics as st
from dataclasses import replace
from .sim import Config, run_one

METRICS = ["unsafe_cmd_pct", "p95_staleness_s", "mean_staleness_s",
           "mission_complete", "holds", "double_exec", "blackout_time_s"]

def _ci95(xs):
    if len(xs) < 2:
        return 0.0
    return 1.96 * st.pstdev(xs) / (len(xs) ** 0.5)

def sweep_loss(losses=(0.0, 0.1, 0.2, 0.3, 0.4), seeds=8, bursty=True,
               blackouts=(), out="figures/sweep_loss.csv"):
    rows = []
    for cert in (False, True):
        for loss in losses:
            runs = [run_one(Config(seed=s, loss_override=loss, bursty=bursty,
                                   certificate=cert, blackouts=blackouts))
                    for s in range(seeds)]
            row = {"certificate": cert, "loss": loss, "seeds": seeds}
            for m in METRICS:
                vals = [r[m] for r in runs]
                row[m] = sum(vals) / len(vals)
                row[m + "_ci"] = _ci95(vals)
            rows.append(row)
    _write(rows, out)
    return rows

def sweep_blackout(durations=(0, 1, 2, 4, 8), loss=0.1, seeds=8,
                   out="figures/sweep_blackout.csv"):
    rows = []
    for cert in (False, True):
        for d in durations:
            bo = ((12, 12 + d),) if d > 0 else ()
            runs = [run_one(Config(seed=s, loss_override=loss, bursty=True,
                                   certificate=cert, blackouts=bo)) for s in range(seeds)]
            row = {"certificate": cert, "blackout_s": d, "seeds": seeds}
            for m in METRICS:
                vals = [r[m] for r in runs]
                row[m] = sum(vals) / len(vals)
                row[m + "_ci"] = _ci95(vals)
            rows.append(row)
    _write(rows, out)
    return rows

def _write(rows, out):
    import os
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out}")

if __name__ == "__main__":
    sweep_loss()
    sweep_blackout()


# A beyond-line-of-sight mission that flies past Wi-Fi's range cliff (~400 m).
BVLOS_MISSION = ((300, 0, 40), (500, 0, 40), (500, 300, 40),
                 (500, 300, 15), (200, 300, 40), (0, 0, 40))

def compare_technologies(seeds=8, t_max=200.0, out="figures/compare_tech.csv"):
    """Run the same BVLOS mission under each technology profile, certificate off and on."""
    from .profiles import PROFILES
    rows = []
    for key, pr in PROFILES.items():
        for cert in (False, True):
            runs = [run_one(Config(seed=s, profile=pr, certificate=cert,
                                   t_max=t_max, waypoints=BVLOS_MISSION))
                    for s in range(seeds)]
            row = {"tech": pr.name, "key": key, "certificate": cert, "seeds": seeds}
            for m in METRICS:
                vals = [r[m] for r in runs]
                row[m] = sum(vals) / len(vals)
                row[m + "_ci"] = _ci95(vals)
            rows.append(row)
    _write(rows, out)
    return rows


def sweep_failover(failover_times=(0.05, 0.25, 0.5, 1.0, 2.0, 4.0), seeds=10,
                   primary="5g_nr", backup="satcom_leo", out="figures/sweep_failover.csv"):
    """Headline operator result: unsafe-command rate vs failover time, single vs dual link."""
    from .profiles import get
    from .scenarios import MISSIONS, apply_environment, ENVIRONMENTS
    m = MISSIONS["inspection"]
    pen = apply_environment(get(primary), ENVIRONMENTS["disaster"])  # long outages
    bak = get(backup)
    rows = []
    # single-link baseline (no backup)
    runs = [run_one(Config(seed=s, profile=pen, certificate=False,
                           t_max=m.t_max, waypoints=m.waypoints)) for s in range(seeds)]
    base = sum(r["unsafe_cmd_pct"] for r in runs) / len(runs)
    for ft in failover_times:
        runs = [run_one(Config(seed=s, profile=pen, backup_profile=bak, failover_s=ft,
                               certificate=False, t_max=m.t_max, waypoints=m.waypoints))
                for s in range(seeds)]
        row = {"failover_s": ft, "single_link_unsafe": base, "seeds": seeds}
        for k in ("unsafe_cmd_pct", "p95_staleness_s", "mission_complete"):
            vals = [r[k] for r in runs]
            row[k] = sum(vals) / len(vals); row[k + "_ci"] = _ci95(vals)
        rows.append(row)
    _write(rows, out)
    return rows

def sweep_scenarios(seeds=6, out="figures/sweep_scenarios.csv"):
    """Mission x environment grid on one technology, certificate off and on."""
    from .profiles import get
    from .scenarios import MISSIONS, ENVIRONMENTS, apply_environment
    rows = []
    for mkey, m in MISSIONS.items():
        for ekey, env in ENVIRONMENTS.items():
            pr = apply_environment(get("lte"), env)
            for cert in (False, True):
                runs = [run_one(Config(seed=s, profile=pr, certificate=cert,
                                       t_max=m.t_max, waypoints=m.waypoints)) for s in range(seeds)]
                row = {"mission": m.name, "environment": env.name, "certificate": cert}
                for k in ("unsafe_cmd_pct", "mission_complete", "p95_staleness_s"):
                    row[k] = sum(r[k] for r in runs) / len(runs)
                rows.append(row)
    _write(rows, out)
    return rows
