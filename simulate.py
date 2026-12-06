"""Reproducible one-axis study of sensor disagreement and UAV fallback."""
from argparse import ArgumentParser
from collections import deque
from csv import DictWriter
from dataclasses import dataclass
from itertools import product
from json import dump
from math import sqrt
from pathlib import Path
from random import Random
from statistics import median

DT = 0.1
STEPS = 120
ONSET = 30
HORIZON = (STEPS - ONSET) * DT
THRESHOLDS = (0.25, 0.40, 0.55, 0.70, 0.85, 1.0, 1.2)
NOISE_LEVELS = (0.12, 0.25, 0.40)
FAULTS = (0.45, 0.8, 1.6, 4.0)
POLICIES = {"n1": 1, "n2": 2, "n3": 3, "n4": 4, "n5": 5, "two_of_three": None}
REFERENCE_THRESHOLD = 0.70
STRESS_POLICIES = ("baseline", "n1", "n3", "two_of_three")
STRESS_CASES = ("nominal", "outlier", "bias", "missing", "shared", "gust", "velocity")


class Monitor:
    """Latch on missing data or when the specified confirmation rule fires."""

    def __init__(self, policy, threshold):
        if policy != "baseline" and policy not in POLICIES:
            raise ValueError(f"Unknown policy: {policy}")
        if threshold <= 0:
            raise ValueError("Threshold must be positive.")
        self.policy = policy
        self.threshold = threshold
        self.latched = False
        self.streak = 0
        self.window = deque(maxlen=3)

    def update(self, difference):
        if self.policy == "baseline" or self.latched:
            return self.latched
        if difference is None:
            self.latched = True
            return True

        breach = difference > self.threshold
        if self.policy == "two_of_three":
            # Startup window is padded by implicit healthy samples.
            self.window.append(breach)
            self.latched = sum(self.window) >= 2
        else:
            self.streak = self.streak + 1 if breach else 0
            self.latched = self.streak >= POLICIES[self.policy]
        return self.latched


def first_switch(policy, threshold, differences):
    monitor = Monitor(policy, threshold)
    return next((tick for tick, residual in enumerate(differences) if monitor.update(residual)), None)


def standard_sensor_errors(seed):
    rng = Random(seed)
    return tuple((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(STEPS))


def detector_batches(count):
    # The common true position cancels algebraically in primary - reference.
    # Each seed yields the same underlying errors for every policy and threshold.
    errors = [standard_sensor_errors(seed) for seed in range(count)]
    for sigma in NOISE_LEVELS:
        signed = [tuple(sigma * (a - b) for a, b, _ in row) for row in errors]
        traces = {bias: [tuple(abs(x + (bias if tick >= ONSET else 0))
                               for tick, x in enumerate(row)) for row in signed]
                  for bias in (0.0, *FAULTS)}
        for policy, threshold in product(POLICIES, THRESHOLDS):
            nominal = sum(first_switch(policy, threshold, row) is not None for row in traces[0.0])
            for bias in FAULTS:
                switches = [first_switch(policy, threshold, row) for row in traces[bias]]
                delays = [(tick - ONSET) * DT for tick in switches if tick is not None and tick >= ONSET]
                early = sum(tick is not None and tick < ONSET for tick in switches)
                censored = sorted([*delays, *([HORIZON] * (count - len(delays)))])
                yield dict(sigma=sigma, bias=bias, policy=policy, threshold=threshold,
                           seeds=count, false=nominal, detected=len(delays), early=early,
                           missed=count-len(delays)-early,
                           median_delay=round(median(delays), 3) if delays else None,
                           p90_penalized=round(censored[(9*count + 9)//10 - 1], 3))


@dataclass(frozen=True)
class Tick:
    tick: int
    primary_m: float | None
    reference_m: float
    residual_m: float | None
    position_m: float
    measured_velocity_mps: float
    disturbance_mps2: float
    applied_mode: str
    applied_mps2: float
    next_position_m: float


def simulate(case, policy, seed, threshold=REFERENCE_THRESHOLD):
    if case not in STRESS_CASES:
        raise ValueError(f"Unknown case: {case}")
    position = velocity = held_position = velocity_error = 0.0
    monitor = Monitor(policy, threshold)
    for tick, (primary_error, reference_error, innovation) in enumerate(standard_sensor_errors(seed)):
        primary = position + 0.25 * primary_error
        reference = position + 0.25 * reference_error
        if tick >= ONSET:
            if case == "missing":
                primary = None
            elif case in {"bias", "shared", "gust", "velocity"} or case == "outlier" and tick == ONSET:
                primary += 4.0
            if case == "shared":
                reference += 4.0
        if primary is not None:
            held_position = primary
        difference = None if primary is None else abs(primary - reference)
        fallback = monitor.update(difference)

        velocity_error = 0.85 * velocity_error + 0.35 * sqrt(1 - 0.85 ** 2) * innovation
        measured = velocity + 0.15 + velocity_error if case == "velocity" else velocity
        gust = 0.8 if case == "gust" and 50 <= tick < 70 else 0.0
        requested = -2.5 * measured if fallback else -1.2 * held_position - 1.6 * measured
        applied = max(-3.0, min(3.0, requested))
        velocity += DT * (applied + gust)
        next_position = position + DT * velocity
        yield Tick(tick, primary, reference, difference, position, measured, gust,
                   "fallback" if fallback else "normal", applied, next_position)
        position = next_position


def summarize(trace):
    first = next((row.tick for row in trace if row.applied_mode == "fallback"), None)
    drift = None
    if first is not None:
        at_switch = trace[first].position_m
        drift = max(abs(row.next_position_m - at_switch) for row in trace[first:])
    return dict(first=first, peak=max(abs(row.next_position_m) for row in trace),
                final=abs(trace[-1].next_position_m), drift=drift)


def stress_batches(count):
    result, replay = [], {}
    for case, policy in product(STRESS_CASES, STRESS_POLICIES):
        runs = []
        for seed in range(1000, 1000 + count):
            trace = tuple(simulate(case, policy, seed))
            runs.append(summarize(trace))
            if seed == 1000:
                replay.setdefault(case, {})[policy] = [
                    [row.tick, round(row.next_position_m, 4), row.applied_mode == "fallback"]
                    for row in trace
                ]
        drift = [r["drift"] for r in runs if r["drift"] is not None]
        result.append(dict(case=case, policy=policy, seeds=count,
                           fallback=len(drift), peak=round(median(r["peak"] for r in runs), 4),
                           final=round(median(r["final"] for r in runs), 4),
                           drift=round(median(drift), 4) if drift else None))
    return result, replay


def csv_file(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = DictWriter(handle, fieldnames=tuple(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=200, help="Runs per scenario/configuration, 1–1000.")
    parser.add_argument("--out", type=Path, default=Path("results/v2"))
    args = parser.parse_args()
    if not 1 <= args.seeds <= 1000:
        parser.error("--seeds must be between 1 and 1000")
    args.out.mkdir(parents=True, exist_ok=True)
    sweep = list(detector_batches(args.seeds))
    stress, replay = stress_batches(args.seeds)
    upper = 1 - 0.05 ** (1 / args.seeds)
    experiment = dict(seeds=args.seeds, dt=DT, duration=STEPS*DT, onset=ONSET*DT,
                      threshold=REFERENCE_THRESHOLD, horizon=HORIZON, zero_upper=upper,
                      detector_runs=len(NOISE_LEVELS)*len(POLICIES)*len(THRESHOLDS)*(1+len(FAULTS))*args.seeds,
                      stress_runs=len(STRESS_CASES)*len(STRESS_POLICIES)*args.seeds,
                      noise=NOISE_LEVELS, faults=FAULTS, thresholds=THRESHOLDS,
                      sweep=sweep, stress=stress, replay=replay)
    csv_file(args.out / "sweep.csv", sweep)
    csv_file(args.out / "stress.csv", stress)
    with (args.out / "study.json").open("w", encoding="utf-8") as handle:
        dump(experiment, handle, separators=(",", ":"))
        handle.write("\n")
    print(f'{experiment["detector_runs"]:,} detector trials and {experiment["stress_runs"]:,} closed-loop runs.')
    print(f"Zero alarms in {args.seeds} runs: exact one-sided 95% bound {100*upper:.2f}%.")
    for row in stress:
        if row["case"] in {"bias", "gust", "velocity"} and row["policy"] in {"n3", "two_of_three"}:
            print(row)


if __name__ == "__main__":
    main()
