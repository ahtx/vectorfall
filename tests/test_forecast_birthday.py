"""Exercise the birthday loop with deterministic NumPy draws and no GPU imports."""
import importlib.util
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import app


@pytest.fixture
def forecast(monkeypatch):
    def birthdays(low, high, size, dtype):
        # Half the trials first repeat on person 23. The rest never repeat.
        draws = np.tile(np.arange(size[1], dtype=dtype), (size[0], 1))
        if size[1] >= 23:
            draws[::2, 22] = 0
        return draws

    cpu = SimpleNamespace(**vars(np))
    cpu.random = SimpleNamespace(randint=birthdays)
    cpu.asnumpy = np.asarray
    cpu.get_default_memory_pool = lambda: SimpleNamespace(free_all_blocks=lambda: None)
    engine = SimpleNamespace(run_on_gpu=lambda job, label, timeout: job(),
                             budget_bytes=lambda: 0, sync=lambda: None, mark_gflops=None)
    monkeypatch.setitem(sys.modules, "cupy", cpu)
    monkeypatch.setitem(sys.modules, "app.engine", engine)
    monkeypatch.setattr(app, "engine", engine, raising=False)
    # Keep the stubbed module out of the normal app.forecast import cache.
    spec = importlib.util.find_spec("app.forecast")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("params,top,observations", [
    ({"max": 1}, 2, "300,000"),
    ({"max": 2}, 2, "300,000"),
    ({"max": 10}, 10, "2,700,000"),
    ({"max": 22}, 22, "6,300,000"),
    ({}, 80, "23,700,000"),
])
def test_birthday_counts_and_threshold(forecast, params, top, observations):
    result = forecast.run("birthday", params)
    assert result["paths"] == 300_000
    assert result["facts"] == [["independent trials", "300,000"],
                               ["group observations", observations]]
    assert result["chart"]["x"] == list(range(2, top + 1))
    simulated, exact = result["chart"]["series"]
    assert simulated["y"] == [0.0 if n < 23 else 0.5 for n in range(2, top + 1)]
    assert len(exact["y"]) == top - 1
    if top < 23:
        assert result["headline"] == "Below 50%"
        assert "up to {} people".format(top) in result["sentence"]
    else:
        assert result["headline"] == "23 people"
        assert exact["y"][20] < 0.5 < exact["y"][21]
