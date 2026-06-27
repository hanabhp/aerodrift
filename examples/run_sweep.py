"""Reproduce the full measurement study and every figure."""
from aerodrift.sweep import (sweep_loss, sweep_blackout, compare_technologies,
                             sweep_failover, sweep_scenarios)
from aerodrift import plots
sweep_loss(seeds=8); sweep_blackout(seeds=8); compare_technologies(seeds=8)
sweep_failover(); sweep_scenarios(seeds=6)
plots.all_plots(); plots.plot_compare_tech(); plots.plot_compare_completion()
plots.plot_failover(); plots.plot_scenario_heatmap()
print("done: see figures/")
