"""Deterministic, one-axis feedback simulation for UAV safety coursework."""
from argparse import ArgumentParser
from csv import DictWriter
from pathlib import Path
from random import Random
from statistics import median

DT = 0.1
TICKS = 120
FAULT_TICK = 30
LIMIT = 0.9
POLICIES = {"baseline": None, "one": 1, "three": 3}
SCENARIOS = ("nominal", "outlier", "disagreement", "missing", "shared_bias")


def sensor_readings(position, tick, scenario, rng):
    """Model two noisy position sources and synthetic sensor faults."""
    primary = position + rng.gauss(0, 0.2)
    reference = position + rng.gauss(0, 0.2)
    if tick >= FAULT_TICK:
        if scenario == "missing":
            primary = None
        elif scenario == "disagreement" or (scenario == "outlier" and tick == FAULT_TICK):
            primary += 4
        elif scenario == "shared_bias":
            primary += 4
            reference += 4
    return primary, reference


def simulate(scenario, policy, seed):
    """Read sensors, select an actuator command, then advance the plant."""
    rng = Random(seed)
    confirmations = POLICIES[policy]
    position = velocity = last_position = 0.0
    streak = 0
    fallback = False
    trace = []
    for tick in range(TICKS):
        primary, reference = sensor_readings(position, tick, scenario, rng)
        residual = None if primary is None else abs(primary - reference)
        streak = streak + 1 if residual is not None and residual > LIMIT else 0
        if confirmations is not None and (primary is None or streak >= confirmations):
            # Latch fallback until the end of the run to avoid switching back on one good sample.
            fallback = True
        if primary is not None:
            last_position = primary
        # Baseline holds the last reading during loss. Fallback brakes using ideal velocity.
        requested = -2.5 * velocity if fallback else -1.2 * last_position - 1.6 * velocity
        applied = max(-3.0, min(3.0, requested))
        mode = "fallback" if fallback else "normal"
        # Semi-implicit integration updates velocity before position.
        next_velocity = velocity + DT * applied
        next_position = position + DT * next_velocity
        trace.append(dict(seed=seed, scenario=scenario, policy=policy, tick=tick,
                          time_s=round(tick * DT, 3), primary_m=primary,
                          reference_m=reference, residual_m=residual, streak=streak,
                          applied_mode=mode, applied_m_s2=applied, position_m=position,
                          velocity_m_s=velocity, next_position_m=next_position))
        position, velocity = next_position, next_velocity
    return trace


def summarize(trace):
    first = next((row["tick"] for row in trace if row["applied_mode"] == "fallback"), None)
    return dict(
        **{key: trace[0][key] for key in ("seed", "scenario", "policy")},
        first_fallback_tick=first,
        fallback_delay_s=round((first - FAULT_TICK) * DT, 3) if first is not None
        and trace[0]["scenario"] != "nominal" and first >= FAULT_TICK else None,
        peak_deviation_m=max(abs(row["next_position_m"]) for row in trace),
    )


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=30, help="Use seeds 0 through N-1.")
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    args.out.mkdir(parents=True, exist_ok=True)

    summary, example_trace = [], []
    for scenario in SCENARIOS:
        for policy in POLICIES:
            for seed in range(args.seeds):
                trace = simulate(scenario, policy, seed)
                if seed == 0:
                    example_trace.extend(trace)
                summary.append(summarize(trace))
    write_csv(args.out / "summary.csv", summary)
    write_csv(args.out / "trace_seed0.csv", example_trace)

    print("Scenario        Policy   Fallback   Median delay   Median peak")
    for scenario in SCENARIOS:
        for policy in POLICIES:
            group = [row for row in summary if row["scenario"] == scenario and row["policy"] == policy]
            switches = sum(row["first_fallback_tick"] is not None for row in group)
            delays = [row["fallback_delay_s"] for row in group if row["fallback_delay_s"] is not None]
            delay = f"{median(delays):.2f} s" if delays else "-"
            peak = median(row["peak_deviation_m"] for row in group)
            print(f"{scenario:15} {policy:8} {switches:2}/{args.seeds:<7} {delay:14} {peak:.3f} m")


if __name__ == "__main__":
    main()
