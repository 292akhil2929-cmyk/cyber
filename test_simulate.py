"""Check the switching contract against simulated input and actuator traces."""
from math import isclose
from unittest import TestCase, main
from simulate import FAULT_TICK, LIMIT, POLICIES, SCENARIOS, TICKS, simulate, summarize


class SafetyTraceTests(TestCase):
    def test_switch_and_applied_acceleration_on_all_reported_runs(self):
        for scenario in SCENARIOS:
            for policy, confirmations in POLICIES.items():
                for seed in range(30):
                    trace = simulate(scenario, policy, seed)
                    self.assertEqual(len(trace), TICKS)
                    due = False
                    last_primary = 0.0
                    exceeds = []
                    for row in trace:
                        primary = row["primary_m"]
                        if primary is not None:
                            last_primary = primary
                        exceeds.append(primary is not None and
                                       abs(primary - row["reference_m"]) > LIMIT)
                        if confirmations is not None:
                            recent = exceeds[-confirmations:]
                            due = due or primary is None or (
                                len(recent) == confirmations and all(recent)
                            )
                        self.assertEqual(row["applied_mode"], "fallback" if due else "normal")
                        velocity = row["velocity_m_s"]
                        expected = -2.5 * velocity if due else -1.2 * last_primary - 1.6 * velocity
                        self.assertTrue(isclose(row["applied_m_s2"], max(-3, min(3, expected))))

    def test_missing_input_switches_same_tick(self):
        for policy in ("one", "three"):
            trace = simulate("missing", policy, 0)
            self.assertEqual(summarize(trace)["first_fallback_tick"], FAULT_TICK)

    def test_sustained_disagreement_waits_two_confirmation_ticks(self):
        self.assertEqual(summarize(simulate("disagreement", "one", 0))["first_fallback_tick"], FAULT_TICK)
        self.assertEqual(summarize(simulate("disagreement", "three", 0))["first_fallback_tick"], FAULT_TICK + 2)

    def test_shared_bias_switches_match_nominal(self):
        for policy in POLICIES:
            for seed in range(30):
                normal = summarize(simulate("nominal", policy, seed))
                shared = summarize(simulate("shared_bias", policy, seed))
                self.assertEqual(normal["first_fallback_tick"], shared["first_fallback_tick"])


if __name__ == "__main__":
    main()
