# Results

The [compact record audit](replay/README.md) now reproduces counts from 90 trials and adds a synthetic parity test. Full logs and trained checkpoints remain local. The tables below describe the original checks. Where a number comes from a local log, the row says so and gives the command that extracts it. Status values:
**Reproduced** (re-computed from the source files named in the row), **Partially**, **Not re-run**.
A number marked "needs local data" can be re-checked only by someone who has the checkpoint or log; a stranger cloning the repo cannot.

Environment of every re-check below: Ubuntu 24.04, Intel i7-13700H, RTX 4060 Laptop (8 GB), Python 3.12.3, torch 2.15.0+cu132, rustc 1.97.1, ROS 2 Jazzy, Gazebo Harmonic 8.11. Re-checked 2026-12-06.

## What anyone can run (no GPU, no ROS, no data)

```bash
(cd rs && cargo test --release)      # 3 core tests pass; 3 parity tests are #[ignore], including one with generated inputs
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-ci.txt
PYTHONPATH=.:ros:q2 python -m pytest -q q2 scripts ros     # 96 passed, 5 skipped
(cd gz/plugins/hold_pad && cmake -S . -B build && cmake --build build && ./build/footprint_test && ./build/hold_margin_test && ./build/load_cell_test && ./build/slip_sensor_test)
```

Five Python tests are skipped: two compare the current simulator with an older version fetched by `git show <commit>`. That commit is not in this repository's history, so they skip with a message instead of failing. The other three skips pre-date this change.

## Claims

| Claim | Value | Source | How it was checked | Status |
| --- | --- | --- | --- | --- |
| Rust policy vs PyTorch | max action error 5.0e-6 (random inputs), 2.6e-6 (SITL observations) | `rs/perch_core/tests/parity.rs`, `ros/dump_reference.py` | See "Parity" below | **Reproduced** (needs local data) |
| Rust belief net vs PyTorch | p_hold 8.3e-7, p_slip 1.5e-6 | same | same | **Reproduced** (needs local data) |
| Python node replay, 7 scenarios | phase and decision match 100%; command error up to **1.09e-5** | `python_node_replay_parity` | same | **Reproduced.** The command metric includes processing beyond neural inference |
| Rust inference time p95 in SITL | 0.11 ms | `infer_ms_stats` in the SITL log | See "Inference time" below | **Reproduced** (needs local data). It is a cumulative p95 of one process on a laptop and covers inference only, not the 100 Hz loop |
| Offline inference benchmark | policy p95 0.016 ms, belief p95 0.164 ms, tick p95 0.0135 ms | `perch_core/src/bin/perch_bench.rs` | `perch_bench` on the dumped fixtures | Measured here; not claimed in the README |
| Rust SITL batch `main_rust_v15` | 10 trials at 1.5 m/s: touch 10/10, full cycle 9/10, false-safe 0/10 | `trials.jsonl` of that batch | counted from the log | **Reproduced** (needs local data) |
| Python SITL batches | 0 m/s: touch 20/20, hold 19/20, cycle 19/20. 1.5 m/s: 20/20 on all. 3 m/s: touch 8/10, hold 8/10, cycle 8/10; false-safe 0 in all | `ros/README_perch_node.md` table; local `trials.jsonl` | counted from the logs | **Reproduced** (needs local data) |
| Deployment-family SITL batches `main_p2y_v0`, `_v15`, `_v3` | 10 trials each at 0, 1.5 and 3 m/s: touch, hold and full cycle 10/10, false-safe 0 | local `trials.jsonl` of each batch; shown in the last card of the demo video | counted from the logs | **Reproduced** (needs local data) |
| Plate incline 55–70° | training range | `sim/quad_perch_env.py` `plate_tilt_deg=(55.0, 70.0)` | read from code | The simulator samples this range. **SITL evaluation fixes the plate at 65°** (`ros/eval_node.py`, `tilt_deg`). So SITL covers 65° only |
| Cart speed 0–3 m/s | training range | `sim/quad_perch_env.py` `veh_speed=(0.0, 3.0)` | read from code | Simulator range. SITL batches cover 0, 1.5 and 3 m/s |
| Q1/Q2 training results (success rates, false-safe on test splits) | see `ros/README_perch_node.md`, `q2/README.md` | `scripts/train.py`, `q2/decide_v4.py` | **Not re-run**: 25–35 min of GPU training per seed | Not re-run |

## Parity (needs the local checkpoint and SITL log)

```bash
PY=python                                  # torch with the same versions as above
RUN=<policy run dir, e.g. runs/p2y_perc_s0>
BELIEF=<belief run dir, e.g. runs/q2_belief_v7_full_s0>
CHECK=$(mktemp -d)
PYTHONPATH=ros $PY ros/dump_reference.py --policy "$RUN" --belief "$BELIEF" --out "$CHECK"
PERCH_RUST_CHECK="$CHECK" cargo test --manifest-path rs/Cargo.toml --release -- --include-ignored --skip synthetic_weights_parity --nocapture
cargo run --manifest-path rs/Cargo.toml --release -p perch_core --bin perch_bench -- "$CHECK"
```

Observed 2026-12-06: both parity tests pass. Largest errors: policy 5.007e-6 (random) and 2.593e-6 (SITL); belief 8.34e-7 (p_hold) and 1.49e-6 (p_slip); replay 4.89e-6 for the full cycle and 1.09e-5 for the six other scenarios.

## Inference time (needs the SITL log)

```bash
python - <<'PY'
import json, glob
for f in sorted(glob.glob("sitl_eval/main_rust_v15/truth_*.jsonl")):
    last = None
    for line in open(f):
        o = json.loads(line)
        if o.get("kind") == "diag" and o["diag"].get("infer_ms_stats"):
            last = o["diag"]["infer_ms_stats"]
    print(f, last)
PY
```

The last value of each file is the running p95 at the end of that trial. Trials 5–10 give 0.112–0.114 ms; earlier trials give 0.051–0.066 ms, because the statistic accumulates over the process lifetime and the policy was not always active. The SITL run was not repeated; the figure comes from the existing log.

## Demo

`docs/media/perch_cycle.gif` (3.2 MB) is the first 38 s of `perchpilot_demo_v2.mp4`, a video drawn from SITL logs by `scripts/make_video.py`. It is not a screen recording and not hardware; the video says so in its footer. Checked against the log of the same trial (`main_p2y_v15`, trial 1): touch at 4.70 s, normal speed 1.29 m/s, tangential 0.20 m/s, alignment 15.5°, outcome `rest`, `cycle_complete` true. These match the values printed in the video.

```bash
ffmpeg -ss 0 -t 38 -i perchpilot_demo_v2.mp4 -vf "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" docs/media/perch_cycle.gif
```

The video file is not in the repository (4.4 MB, `*.mp4` is git-ignored). The video was rendered on 2026-11-20; the render was not repeated here.

## Not covered

- No real hardware. The whole project is simulation (GPU simulator, Gazebo Harmonic, PX4 v1.15.4 SITL).
- No log or checkpoint is published, so the rows marked "needs local data" cannot be verified by an outside reader yet.
