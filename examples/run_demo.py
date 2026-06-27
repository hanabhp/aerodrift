"""Certificate on vs off, 15% loss with a 4s blackout DURING the mission."""
from aerodrift import Config, run_one
common = dict(seed=1, loss_override=0.15, blackouts=((12, 16),))
print("WITHOUT certificate:", run_one(Config(certificate=False, **common)))
print("WITH    certificate:", run_one(Config(certificate=True,  **common)))
