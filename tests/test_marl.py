"""MARL components: network gradients, policies, checkpoints, honest fallback."""
import numpy as np
import pytest

import agents.iql as iql_mod
import agents.mappo as mappo_mod
from agents.nn import MLP, softmax
from agents.registry import make_policy
from config.settings import SimConfig
from core.actions import N_ACTIONS
from core.observation import OBS_DIM, STATE_DIM, build_observations, global_state
from core.simulation import SmartGridSimulation


def test_mlp_gradient_matches_numerical():
    rng = np.random.default_rng(0)
    net = MLP([4, 6, 3], rng)
    x = rng.normal(size=(5, 4))
    target = rng.normal(size=(5, 3))
    loss = lambda: 0.5 * ((net.forward(x)[0] - target) ** 2).sum()
    out, acts = net.forward(x)
    grads = net.backward(acts, out - target)
    for p, g in zip(net.params(), grads):
        idx = tuple(rng.integers(0, s) for s in p.shape)
        old = p[idx]
        p[idx] = old + 1e-6; lp = loss()
        p[idx] = old - 1e-6; lm = loss()
        p[idx] = old
        assert (lp - lm) / 2e-6 == pytest.approx(g[idx], rel=1e-4, abs=1e-7)


def test_observation_shapes():
    sim = SmartGridSimulation(SimConfig())
    obs, dicts = build_observations(sim)
    assert obs.shape == (6, OBS_DIM)
    assert global_state(obs).shape == (6, STATE_DIM)
    assert set(dicts[0]) >= {"demand_kwh", "solar_kwh", "soc", "surplus_kwh", "deficit_kwh", "grid_price", "p2p_price"}


def test_iql_state_ids_in_range():
    for hour in np.arange(0, 24, 0.25):
        for soc in (0.0, 0.5, 1.0):
            for net in (-3, -0.5, 0, 0.5, 3):
                s = iql_mod.discretise({"hour": hour, "soc": soc, "solar_kwh": max(net, 0) * 0.25,
                                        "demand_kwh": max(-net, 0) * 0.25})
                assert 0 <= s < iql_mod.N_STATES


def test_trained_policies_are_deterministic_and_valid():
    for key in ("mappo", "iql"):
        p = make_policy(key, SimConfig())
        if p.status != "ready":
            pytest.skip("checkpoint not trained")
        sim = SmartGridSimulation(SimConfig(policy=key))
        obs, dicts = build_observations(sim)
        a1, d1 = p.act(obs, dicts)
        a2, _ = p.act(obs, dicts)
        assert a1 == a2 and all(0 <= a < N_ACTIONS for a in a1)
        if key == "mappo":
            assert np.allclose([sum(d["action_probabilities"]) for d in d1], 1.0, atol=0.01)


def test_missing_checkpoint_gives_labelled_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(mappo_mod, "MAPPO_PATH", str(tmp_path / "none.npz"))
    monkeypatch.setattr(iql_mod, "IQL_PATH", str(tmp_path / "none.npz"))
    for key in ("mappo", "iql"):
        p = make_policy(key, SimConfig())
        assert p.status == "fallback"
        assert "FALLBACK" in p.name and "not found" in p.status_message


def test_softmax_rows_sum_to_one():
    z = np.random.default_rng(0).normal(size=(10, 5)) * 50
    assert np.allclose(softmax(z).sum(axis=1), 1.0)
