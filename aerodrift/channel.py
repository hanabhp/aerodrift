"""Aerial command-and-control channel, parameterized from 3GPP TR 36.777.

This is a deliberately compact, documented model: LOS probability that rises with UAV
altitude, log-distance path loss for the LOS and NLOS cases, a received-SINR computation,
and a block-error-to-packet-loss mapping. It is not a full ray-tracer; the paper states
exactly this, and the model is parameterized from published aerial-LTE values so the
numbers are reproducible rather than hand-set. Real measurement traces can replace it via
`TraceChannel`.
"""
from __future__ import annotations
import math

class AerialChannel:
    def __init__(self, fc_ghz=2.0, tx_dbm=23.0, noise_dbm=-95.0,
                 interference_margin_db=6.0, sinr_floor_db=-3.0, seed_rng=None):
        self.fc = fc_ghz
        self.tx = tx_dbm
        self.noise = noise_dbm
        self.intf = interference_margin_db
        self.sinr_floor = sinr_floor_db   # below this, link is effectively down
        self.rng = seed_rng

    def p_los(self, height_m, horiz_m):
        """LOS probability rising with UAV height (TR 36.777 UMa-AV trend, simplified).
        At low altitude the ground clutter dominates; above ~100 m LOS approaches 1."""
        h = max(1.0, height_m)
        # smooth monotone increase in height, mild decrease with horizontal distance
        base = 1.0 - math.exp(-h / 60.0)
        far = math.exp(-horiz_m / 4000.0)
        return max(0.0, min(1.0, base * (0.7 + 0.3 * far)))

    def path_loss_db(self, dist3d_m, los):
        """Log-distance path loss; LOS lighter than NLOS (dB)."""
        d = max(1.0, dist3d_m)
        fspl = 32.4 + 20 * math.log10(d / 1000.0) + 20 * math.log10(self.fc)  # +GHz/km form
        return fspl + (0.0 if los else 18.0)   # NLOS excess loss

    def sinr_db(self, height_m, horiz_m):
        d3d = math.hypot(height_m, horiz_m)
        plos = self.p_los(height_m, horiz_m)
        # expected path loss as LOS/NLOS mixture
        pl = plos * self.path_loss_db(d3d, True) + (1 - plos) * self.path_loss_db(d3d, False)
        rx = self.tx - pl
        return rx - self.noise - self.intf

    def loss_prob(self, height_m, horiz_m):
        """Map SINR to a packet-loss probability via a logistic BLER curve."""
        sinr = self.sinr_db(height_m, horiz_m)
        if sinr <= self.sinr_floor:
            return 1.0
        # logistic centered near 5 dB: high loss at low SINR, low loss at high SINR
        return 1.0 / (1.0 + math.exp(1.1 * (sinr - 5.0)))


class TraceChannel:
    """Drop-in replacement driven by a real measurement trace: a list of (t, loss_prob)."""
    def __init__(self, samples):
        self.samples = sorted(samples)

    def loss_prob_at(self, t):
        lo = 0.0
        for ts, lp in self.samples:
            if ts <= t:
                lo = lp
            else:
                break
        return lo


class GilbertElliott:
    """Two-state bursty loss (good/bad), the standard model for cellular packet loss.
    Losses cluster in 'bad' runs, which is what drives staleness bursts and, in turn,
    unsafe commands; iid loss does not. Steady-state loss ~ pi_bad*loss_bad."""
    def __init__(self, p_gb=0.02, p_bg=0.06, loss_good=0.0, loss_bad=1.0, rng=None):
        # bad state is a short outage; p_bg sets mean burst length (~1/p_bg steps).
        self.p_gb = p_gb       # good->bad per step
        self.p_bg = p_bg       # bad->good per step
        self.loss_good = loss_good
        self.loss_bad = loss_bad
        self.rng = rng
        self.bad = False

    def step(self):
        u = self.rng.random() if self.rng is not None else 0.0
        if self.bad:
            if u < self.p_bg:
                self.bad = False
        else:
            if u < self.p_gb:
                self.bad = True

    @property
    def loss(self):
        return self.loss_bad if self.bad else self.loss_good

    def configure(self, mean_outage_s, outage_frac, loss_good, state_dt):
        """Set transition probs from a technology profile: outage = full loss, with the
        given mean duration and steady-state fraction; good-state loss = loss_good."""
        self.loss_good = loss_good
        self.loss_bad = 1.0
        self.p_bg = min(1.0, state_dt / max(1e-6, mean_outage_s))
        pi = min(0.85, max(0.0, outage_frac))
        self.p_gb = (pi * self.p_bg) / (1.0 - pi) if pi < 1.0 else 1.0

    def scale_to_mean(self, target_mean):
        """Outage model: bad = full loss. Tune p_gb so steady-state outage fraction ~ mean,
        keeping the burst length (1/p_bg) fixed, so higher mean loss = more frequent outages."""
        self.loss_good = 0.0
        self.loss_bad = 1.0
        m = min(0.85, max(0.0, target_mean))
        self.p_gb = (m * self.p_bg) / (1.0 - m) if m < 1.0 else 1.0
