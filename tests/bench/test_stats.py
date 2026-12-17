import importlib.util
from pathlib import Path

import pytest

_s = importlib.util.spec_from_file_location("bench_stats", Path(__file__).resolve().parents[2] / "scripts/bench/stats.py")
stats = importlib.util.module_from_spec(_s)
_s.loader.exec_module(stats)


def test_percentiles_of_known_series():
    v = list(range(1, 101))
    assert stats.percentile(v, 50) == pytest.approx(50.5)
    assert stats.percentile(v, 95) == pytest.approx(95.05)
    assert stats.percentile([7], 95) == 7
    s = stats.summary([3, 1, 2])
    assert (s["n"], s["min"], s["p50"], s["max"], s["mean"]) == (3, 1, 2, 3, 2)


def test_empty_raises():
    with pytest.raises(ValueError):
        stats.percentile([], 50)
