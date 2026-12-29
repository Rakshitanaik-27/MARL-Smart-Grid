"""
Tiny neural-network library in pure NumPy (no PyTorch needed on Windows).

MLP with tanh hidden layers, manual back-propagation and the Adam optimiser.
Used by the MAPPO actor (policy) and the centralised critic (value function).
Gradient correctness is checked numerically in tests/test_marl.py.
"""
from __future__ import annotations

from typing import List

import numpy as np


class MLP:
    def __init__(self, sizes: List[int], rng: np.random.Generator, out_scale: float = 1.0):
        self.sizes = sizes
        self.W, self.b = [], []
        for i, (a, c) in enumerate(zip(sizes[:-1], sizes[1:])):
            scale = np.sqrt(1.0 / a) * (out_scale if i == len(sizes) - 2 else 1.0)
            self.W.append(rng.normal(0, scale, (a, c)))
            self.b.append(np.zeros(c))

    def params(self):
        return self.W + self.b

    def forward(self, x: np.ndarray):
        acts = [x]
        h = x
        for i in range(len(self.W)):
            z = h @ self.W[i] + self.b[i]
            h = np.tanh(z) if i < len(self.W) - 1 else z
            acts.append(h)
        return h, acts

    def backward(self, acts, dout: np.ndarray):
        gW = [None] * len(self.W)
        gb = [None] * len(self.b)
        g = dout
        for i in reversed(range(len(self.W))):
            gW[i] = acts[i].T @ g
            gb[i] = g.sum(axis=0)
            if i > 0:
                g = (g @ self.W[i].T) * (1 - acts[i] ** 2)
        return gW + gb

    def state_dict(self):
        d = {f"W{i}": w for i, w in enumerate(self.W)}
        d.update({f"b{i}": b for i, b in enumerate(self.b)})
        return d

    def load_state_dict(self, d):
        self.W = [d[f"W{i}"] for i in range(len(self.W))]
        self.b = [d[f"b{i}"] for i in range(len(self.b))]


class Adam:
    def __init__(self, params, lr=3e-4, b1=0.9, b2=0.999, eps=1e-8, max_norm=0.5):
        self.lr, self.b1, self.b2, self.eps, self.max_norm = lr, b1, b2, eps, max_norm
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]
        self.t = 0

    def step(self, params, grads):
        norm = np.sqrt(sum(float((g ** 2).sum()) for g in grads))
        if norm > self.max_norm:
            grads = [g * self.max_norm / (norm + 1e-12) for g in grads]
        self.t += 1
        for i, (p, g) in enumerate(zip(params, grads)):
            self.m[i] = self.b1 * self.m[i] + (1 - self.b1) * g
            self.v[i] = self.b2 * self.v[i] + (1 - self.b2) * g * g
            mh = self.m[i] / (1 - self.b1 ** self.t)
            vh = self.v[i] / (1 - self.b2 ** self.t)
            p -= self.lr * mh / (np.sqrt(vh) + self.eps)
        return norm


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)
