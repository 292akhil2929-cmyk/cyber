# Safety in UAV Cyber-Physical Systems

CS F436 mini-project, Topic 2. A one-axis simulator compares normal position control with two policies that switch to a braking controller when position readings disagree.

The model uses synthetic sensor data and an ideal lateral velocity measurement. All measurements in the results come from simulation.

## Run

Use Python 3.10 or later. The simulator and tests use the standard library.

```console
python simulate.py --seeds 30 --out results
python -m unittest -v
```

The first command runs each combination of five scenarios, three policies, and thirty seeds for a total of 450 runs. It writes one row per run to `results/summary.csv` and one row per tick for seed 0 to `results/trace_seed0.csv`. It also prints aggregate results. The sample console output is in `sample_run.txt`.

## How the model works

1. Set the cross-track position and velocity to zero. The target is zero cross-track displacement.
2. Sample two noisy position measurements every 0.10 seconds. Fault scenarios begin at tick 30 and use either a synthetic position offset, a missing value, or a shared offset.
3. Compare the absolute position difference against 0.90 m. Switch after either one or three consecutive exceedances, depending on the policy. Both monitored policies switch immediately on a missing primary reading. Once switched, latch fallback through the end of the simulation.
4. Select the normal position controller or the velocity-damping fallback. Clip acceleration to ±3 m/s², then advance the plant and log the applied command.
5. Measure the absolute peak true position, first fallback tick, and delay from fault onset. The run summary leaves delay blank for nominal runs, runs with no switch, and switches before fault onset.

For a quick demonstration run `python simulate.py --seeds 1 --out demo_results`. Find the `disagreement,three` trace and look at ticks 29–33. In the full experiment the three-sample policy switched in 0 of 30 nominal runs and all 30 sustained-disagreement runs.

## Test coverage

The tests independently reconstruct the required switch from the recorded sensor stream and check the applied acceleration over all 450 runs. Focused checks cover immediate fallback on position loss, two extra confirmation ticks in the sustained case, and identical switching ticks for nominal versus shared-bias runs.

## Web replay

The Vercel site replays the checked-in seed-zero trace and calculates the scenario summaries directly from the checked-in CSVs. Use the scenario controls and time slider to inspect the applied mode and deviation. The report PDF is included alongside the simulator and test output.
