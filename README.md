# UAV safety under uncertain navigation

CS F436, Topic 2. This revision studies the engineering trade-off between fast fallback and false interventions in a synthetic, one-axis UAV model.

## Reproduce

Python 3.10 or later. The simulator and tests need only the standard library.

```console
python -m unittest -v
python simulate.py --seeds 200 --out results/v2
python -m http.server 8080
```

The measured console output is in `sample_run.txt`. Open http://localhost:8080 for the results dashboard. The GitHub-linked production deployment is https://cyber-psi-seven.vercel.app/.

## What the experiments measure

- 126,000 detector trials across five consecutive-sample rules, a two-of-three comparator, seven thresholds, three sensor-noise levels, four fault magnitudes, and nominal controls. Nominal trials are generated once per setting.
- 5,600 closed-loop simulations using a separate seed range and a fixed threshold of 0.70 m. Median peak and absolute final offset include all runs. Post-fallback drift is the largest distance from the switch position and is summarized over switched runs only.
- Sweep delay starts at the synthetic bias onset. Conditional median uses post-fault detections. The penalized p90 scores premature switches and misses at the full 9 s observation window. Nominal false alarms are counted per 12 s run. Zero observations in 200 synthetic trials give a one-sided 95% upper bound of 1.49% under the independent-run assumption.

The plant uses fixed-step clipped acceleration and velocity damping in fallback. The gust adds 0.8 m/s² between 5 and 7 s. The velocity stress adds 0.15 m/s of bias plus AR(1) noise (coefficient 0.85, stationary SD 0.35 m/s) to the shared velocity estimate used by both controllers. All results come from simulation. The initial study's CSVs remain in `results/` for reproducibility. The revised site reads `results/v2/study.json`.

## Independent acceptance checks

The oracle derives the required switch from immutable event indices and literal patterns. It does not call the monitor to calculate the expected answer. The tests check every recorded applied mode and fallback command in the 5,600 closed-loop runs, exhaustively compare 13,122 short event sequences across policies, and confirm rejection of early switch, late switch, dropped latch, and wrong acceleration mutations.

## Art credit

[Quadcopter camera drone in flight](https://commons.wikimedia.org/wiki/File:Quadcopter_camera_drone_in_flight.jpg) by Josh Sorenson, CC0, resized and tinted in the site. Illustrative photograph.
