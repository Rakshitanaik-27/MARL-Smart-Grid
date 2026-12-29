"""
Train both MARL algorithms and refresh the evaluation results.

    python -m training.train_all            (full: ~45-60 min on a laptop)
    python -m training.train_all --quick    (smoke run: ~1 min, weaker agents)

This is NEVER started by the dashboard. Pre-trained checkpoints are shipped in models/.
"""
import argparse

from evaluation.evaluate import evaluate_all
from training import train_iql, train_mappo

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    train_iql.train(episodes=600 if a.quick else 24000)
    train_mappo.train(iterations=20 if a.quick else 1800)
    evaluate_all()
