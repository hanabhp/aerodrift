"""Sanity tests: determinism, certificate soundness, and the staleness->unsafe trend."""
from aerodrift import Config, run_one

def test_deterministic():
    a = run_one(Config(seed=3, loss_override=0.2))
    b = run_one(Config(seed=3, loss_override=0.2))
    assert a == b

def test_certificate_zero_unsafe():
    # across loss levels the certificate must never admit an unsafe command
    for loss in (0.0, 0.2, 0.4):
        r = run_one(Config(seed=1, loss_override=loss, certificate=True))
        assert r["unsafe_cmd_pct"] == 0.0

def test_unsafe_rises_without_certificate():
    lo = run_one(Config(seed=1, loss_override=0.0, certificate=False))
    hi = run_one(Config(seed=1, loss_override=0.4, certificate=False))
    assert hi["unsafe_cmd_pct"] >= lo["unsafe_cmd_pct"]

if __name__ == "__main__":
    test_deterministic(); test_certificate_zero_unsafe(); test_unsafe_rises_without_certificate()
    print("all tests passed")
