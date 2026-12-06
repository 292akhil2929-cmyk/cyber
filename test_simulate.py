"""Independent acceptance oracle and mutation checks for the hybrid switch."""
from dataclasses import replace
from itertools import combinations, product
from math import isclose
from unittest import TestCase, main

from simulate import POLICIES, STRESS_CASES, STRESS_POLICIES, first_switch, simulate


def expected_tick(symbols, policy):
    """Specify the earliest qualifying index from immutable event indices."""
    if policy == "baseline":
        return None
    breach_indices = [i for i, symbol in enumerate(symbols) if symbol == "X"]
    missing_indices = [i for i, symbol in enumerate(symbols) if symbol == "M"]
    if policy == "two_of_three":
        candidates = [j for i, j in combinations(breach_indices, 2) if j - i <= 2]
    else:
        # Acceptance is a literal substring match, with no latch or counter state.
        needle = "X" * int(policy[1:])
        offset = symbols.find(needle)
        candidates = [offset + len(needle) - 1] if offset >= 0 else []
    return min([*missing_indices, *candidates], default=None)


def assert_applied_contract(trace, required_tick):
    """Check external actuator observations against a separately supplied schedule."""
    for row in trace:
        braking_due = required_tick is not None and row.tick >= required_tick
        mode = "fallback" if braking_due else "normal"
        if row.applied_mode != mode:
            raise AssertionError(f"Tick {row.tick}: expected {mode}, got {row.applied_mode}")
        if braking_due:
            v = row.measured_velocity_mps
            target = 3 if v < -1.2 else -3 if v > 1.2 else -2.5 * v
            if not isclose(row.applied_mps2, target, abs_tol=1e-12):
                raise AssertionError(f"Tick {row.tick}: incorrect braking command")


class SwitchingAcceptanceTests(TestCase):
    def test_exhaustive_short_inputs_against_declarative_oracle(self):
        values = {".": 0.7, "X": 0.9, "M": None}
        for sample in product(".XM", repeat=7):
            symbols = "".join(sample)
            for policy in POLICIES:
                with self.subTest(symbols=symbols, policy=policy):
                    actual = first_switch(policy, 0.7, (values[s] for s in sample))
                    self.assertEqual(actual, expected_tick(symbols, policy))

    def test_literal_fixtures_show_confirmation_policies_differ(self):
        cases = [("..XXX", "n3", 4), (".X.X.", "two_of_three", 3),
                 (".X.X.", "n3", None), ("..M..", "n5", 2)]
        for symbols, policy, expected in cases:
            residuals = [{".": 0.7, "X": 1.0, "M": None}[value] for value in symbols]
            self.assertEqual(first_switch(policy, 0.7, residuals), expected)

    def test_all_closed_loop_traces_match_independent_scheduling_and_actuation(self):
        for case, policy, seed in product(STRESS_CASES, STRESS_POLICIES, range(1000, 1200)):
            trace = tuple(simulate(case, policy, seed))
            events = "".join("M" if row.primary_m is None else
                             "X" if abs(row.primary_m - row.reference_m) > 0.7 else "."
                             for row in trace)
            assert_applied_contract(trace, expected_tick(events, policy))

    def test_oracle_rejects_late_early_unlatched_and_corrupted_output(self):
        # The hand-derived first fallback tick for this strong-bias fixture is 32.
        original = tuple(simulate("bias", "n3", 1000))
        assert_applied_contract(original, 32)
        defects = ((32, {"applied_mode": "normal"}), (31, {"applied_mode": "fallback"}),
                   (48, {"applied_mode": "normal"}), (38, {"applied_mps2": 2.9}))
        for tick, changes in defects:
            trace = list(original)
            trace[tick] = replace(trace[tick], **changes)
            with self.subTest(tick=tick):
                with self.assertRaises(AssertionError):
                    assert_applied_contract(trace, 32)


if __name__ == "__main__":
    main()
