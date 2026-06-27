"""Generate the measurement figures from the sweep CSVs. House style: dark series,
axis lines on the left and bottom only, 2pt lines, minimal chrome."""
from __future__ import annotations
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HANA = "#9400D3"   # cert
ION = "#DC143C"    # no cert

def _read(path):
    with open(path) as f:
        return list(csv.DictReader(f))

def _style(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(direction="out")

def plot_unsafe_vs_loss(csv_path="figures/sweep_loss.csv", out="figures/unsafe_vs_loss.png"):
    rows = _read(csv_path)
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    for cert, color, lab in ((False, ION, "no certificate"), (True, HANA, "Ripcord")):
        xs = [float(r["loss"]) * 100 for r in rows if r["certificate"] == str(cert)]
        ys = [float(r["unsafe_cmd_pct"]) for r in rows if r["certificate"] == str(cert)]
        es = [float(r.get("unsafe_cmd_pct_ci", 0)) for r in rows if r["certificate"] == str(cert)]
        ax.errorbar(xs, ys, yerr=es, color=color, lw=2, marker="o", ms=4, capsize=2, label=lab)
    ax.set_xlabel("mean link loss (%)"); ax.set_ylabel("unsafe commands (%)")
    _style(ax); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)

def plot_completion_vs_loss(csv_path="figures/sweep_loss.csv", out="figures/completion_vs_loss.png"):
    rows = _read(csv_path)
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    for cert, color, lab in ((False, ION, "no certificate"), (True, HANA, "Ripcord")):
        xs = [float(r["loss"]) * 100 for r in rows if r["certificate"] == str(cert)]
        ys = [float(r["mission_complete"]) * 100 for r in rows if r["certificate"] == str(cert)]
        ax.plot(xs, ys, color=color, lw=2, marker="s", ms=4, label=lab)
    ax.set_xlabel("mean link loss (%)"); ax.set_ylabel("mission completion (%)")
    ax.set_ylim(0, 105); _style(ax); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)

def plot_staleness_vs_loss(csv_path="figures/sweep_loss.csv", out="figures/staleness_vs_loss.png"):
    rows = [r for r in _read(csv_path) if r["certificate"] == "False"]
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    xs = [float(r["loss"]) * 100 for r in rows]
    ys = [float(r["p95_staleness_s"]) for r in rows]
    ax.bar(xs, ys, width=6, color="#1a1a1a", hatch="///", edgecolor="white")
    ax.set_xlabel("mean link loss (%)"); ax.set_ylabel("p95 staleness (s)")
    _style(ax); fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)

def plot_unsafe_vs_blackout(csv_path="figures/sweep_blackout.csv", out="figures/unsafe_vs_blackout.png"):
    rows = _read(csv_path)
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    for cert, color, lab in ((False, ION, "no certificate"), (True, HANA, "Ripcord")):
        xs = [float(r["blackout_s"]) for r in rows if r["certificate"] == str(cert)]
        ys = [float(r["unsafe_cmd_pct"]) for r in rows if r["certificate"] == str(cert)]
        ax.plot(xs, ys, color=color, lw=2, marker="o", ms=4, label=lab)
    ax.set_xlabel("blackout duration (s)"); ax.set_ylabel("unsafe commands (%)")
    _style(ax); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)

def all_plots():
    plot_unsafe_vs_loss(); plot_completion_vs_loss()
    plot_staleness_vs_loss(); plot_unsafe_vs_blackout()

if __name__ == "__main__":
    all_plots()


def plot_compare_tech(csv_path="figures/compare_tech.csv", out="figures/compare_tech.png"):
    rows = _read(csv_path)
    techs = [r["tech"] for r in rows if r["certificate"] == "False"]
    off = [float(r["unsafe_cmd_pct"]) for r in rows if r["certificate"] == "False"]
    on = [float(r["unsafe_cmd_pct"]) for r in rows if r["certificate"] == "True"]
    import numpy as np
    x = np.arange(len(techs)); w = 0.38
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    ax.bar(x - w/2, off, w, color="#1a1a1a", hatch="///", edgecolor="white", label="no certificate")
    ax.bar(x + w/2, on, w, color=HANA, hatch="...", edgecolor="white", label="Ripcord")
    ax.set_xticks(x); ax.set_xticklabels(techs, rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("unsafe commands (%)")
    _style(ax); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)

def plot_compare_completion(csv_path="figures/compare_tech.csv", out="figures/compare_completion.png"):
    rows = [r for r in _read(csv_path) if r["certificate"] == "False"]
    import numpy as np
    techs = [r["tech"] for r in rows]
    comp = [float(r["mission_complete"]) * 100 for r in rows]
    x = np.arange(len(techs))
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    ax.bar(x, comp, 0.6, color="#1a1a1a", hatch="///", edgecolor="white")
    ax.set_xticks(x); ax.set_xticklabels(techs, rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("mission completion (%)"); ax.set_ylim(0, 105)
    _style(ax); fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)


def plot_failover(csv_path="figures/sweep_failover.csv", out="figures/failover.png"):
    rows = _read(csv_path)
    xs = [float(r["failover_s"]) for r in rows]
    dual = [float(r["unsafe_cmd_pct"]) for r in rows]
    single = float(rows[0]["single_link_unsafe"])
    fig, ax = plt.subplots(figsize=(4.4, 2.9))
    ax.axhline(single, color=ION, lw=2, ls="--", label="single link (5G only)")
    ax.plot(xs, dual, color=HANA, lw=2, marker="o", ms=4, label="dual link (5G + SATCOM)")
    ax.set_xlabel("failover time (s)"); ax.set_ylabel("unsafe commands (%)")
    _style(ax); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)


def plot_scenario_heatmap(csv_path="figures/sweep_scenarios.csv", out="figures/scenario_heatmap.png"):
    import numpy as np
    rows = [r for r in _read(csv_path) if r["certificate"] in ("False", False)]
    missions = sorted(set(r["mission"] for r in rows))
    envs = sorted(set(r["environment"] for r in rows))
    M = np.zeros((len(missions), len(envs)))
    for r in rows:
        M[missions.index(r["mission"]), envs.index(r["environment"])] = float(r["unsafe_cmd_pct"])
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    im = ax.imshow(M, cmap="magma", aspect="auto")
    ax.set_xticks(range(len(envs))); ax.set_xticklabels(envs, rotation=25, ha="right", fontsize=8)
    ax.set_yticks(range(len(missions))); ax.set_yticklabels(missions, fontsize=8)
    for i in range(len(missions)):
        for j in range(len(envs)):
            ax.text(j, i, f"{M[i,j]:.2f}", ha="center", va="center", color="white", fontsize=7)
    fig.colorbar(im, ax=ax, label="unsafe commands (%)")
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)
    print("wrote", out)
