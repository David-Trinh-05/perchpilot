# PerchPilot

[![CI](https://github.com/David-Trinh-05/perchpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/David-Trinh-05/perchpilot/actions/workflows/ci.yml)

Quadrotor learning **agile perching on inclined plates (55–70°) mounted on a moving cart (0–3 m/s)**, with **attachment verification before motors-off** and a full **perch–rest–depart** cycle. Simulation only: a GPU PyTorch simulator, Gazebo Harmonic and PX4 v1.15.4 SITL. No truth pose at test time and no depth camera. The simulator samples the plate angle and cart speed over these ranges; the SITL evaluations in this repository fix the plate at 65° and use cart speeds of 0, 1.5 and 3 m/s ([details](docs/RESULTS.md)).

Course project for *Robotics & AI (PRRO317129)*. Detailed setup and reproduction commands (Vietnamese): [`README_vi.md`](README_vi.md).

![Quadrotor approaching a plate on a cart at 1.5 m/s, perching, resting, then departing; plots of thrust, body rates and load cell](docs/media/perch_cycle.gif)

*Simulation, not a real drone and not a screen recording. One perch–rest–depart cycle (trial 1 of SITL batch `main_p2y_v15`: cart 1.5 m/s, plate 65°), redrawn from the Gazebo and PX4 SITL logs at 0.4× speed. Captions in the video are in Vietnamese. The video is built by `scripts/make_video.py --montage` (see [`README_vi.md`](README_vi.md) §3.6) and needs the local logs; the GIF is its first 38 s ([how](docs/RESULTS.md#demo)).*

| Folder | Content |
|---|---|
| [`sim/`](sim) | GPU simulator: quad + moving cart + inclined plate, PX4-like command delay, camera FOV, odometry noise, Kalman filter, optional 4-motor saturation/airmode model; contact-phase simulator for attachment verification |
| [`rl/`](rl) | Minimal PPO (asymmetric critic, warm start with input expansion) |
| [`q2/`](q2) | Attachment verification: dataset, 1D-CNN belief net, decision rules (learned D-thr, FSM baselines B4a–B4e), locked-threshold evaluation protocol with paired bootstrap |
| [`ros/`](ros) | ROS 2 nodes: policy node, tag/camera simulator, evaluator, Q2 verifier, browser dashboard; weight export for the Rust node |
| [`rs/`](rs) | Onboard node rewritten in Rust: `perch_core` (perception KF, phase machine, Q2 rules, pure-Rust f32 MLP/1D-CNN inference) and `perch_node` (ROS 2 via `r2r`). Same topics and log format as the Python node; maximum observed difference 5.01e-6 on policy and belief outputs (replayed commands ≤ 1.1e-5), inference p95 0.11 ms in SITL |
| [`gz/`](gz) | Gazebo world, `x500_perch` model, `HoldPad` C++ system plugin (finite holding force, load cell, optical slip sensor) |
| [`px4_patches/`](px4_patches) | PX4 patch: "perch mode" so the land detector allows re-arming on a moving vehicle |
| [`scripts/`](scripts) | Training, evaluation, sensitivity, isolated SITL launch, batch SITL evaluation, tables, figures, video from logs |

## Architecture

```mermaid
flowchart LR
    subgraph Train["Training (GPU PyTorch)"]
        Sim["sim/: quad + moving cart + inclined plate, PX4-like delay, noise"] --> PPO["rl/: PPO policy"]
        Sim --> Q2["q2/: attachment dataset, 1D-CNN belief net, decision rules"]
    end
    PPO -- "weight export" --> Node
    Q2 -- "weight export" --> Node
    subgraph SITL["PX4 v1.15.4 SITL + Gazebo Harmonic"]
        PX4["PX4 with perch-mode patch"] --> Gz["gz/: x500_perch, moving cart, HoldPad plugin"]
    end
    Node["Onboard node: ros/ Python or rs/ Rust<br/>perception KF, policy, phase machine, attachment check"] -- "offboard commands" --> PX4
    Gz -- "odometry, tag detections, load cell, slip sensor" --> Node
    Eval["Evaluator and batch SITL scripts"] -.-> Node
```

Each perch cycle runs through the phases approach, perch, verify attachment, rest and depart. Motors are switched off only after the verification step confirms the attachment. The Python and Rust nodes use the same topics and log format.

## Quick start

No GPU, ROS or data needed (3 Rust tests, about 10 s after the first build):

```bash
(cd rs && cargo test --release)
```

The full CPU test set and the C++ plugin tests are listed in [`docs/RESULTS.md`](docs/RESULTS.md#what-anyone-can-run-no-gpu-no-ros-no-data). Training and SITL need the GPU/ROS setup below.

```bash
PY=python3   # Python 3.12 with torch (CUDA), numpy, matplotlib
$PY scripts/train.py --name g1 --phase P0 --minutes 30 --seed 1 --out_root "${PERCHPILOT_DATA:-./data}/runs"   # Q1, privileged state, no delay
$PY scripts/train.py --name p1 --phase P1 --minutes 25 --calib --hist --asym --gate --out_root "${PERCHPILOT_DATA:-./data}/runs" \
    --tw 1.9,2.6 --pad_offset 0.227 --init "${PERCHPILOT_DATA:-./data}/runs/g1/best.pt"              # Q1 with PX4-like delay
(cd gz/plugins/hold_pad && cmake -S . -B build && cmake --build build)  # Gazebo HoldPad plugin + C++ tests
(cd rs && cargo test --release)                                          # Rust core (no ROS needed)
(cd rs && cargo build --release -p perch_node --features ros)          # Rust ROS 2 node (source ROS 2 Jazzy + px4_msgs first)
```

## Results

[`docs/RESULTS.md`](docs/RESULTS.md) lists each published number with its source, how it was re-checked and whether it needs local data. Headline: the largest observed difference across policy and belief outputs was 5.01e-6. Ten Rust SITL trials at 1.5 m/s gave 10/10 touches and 9/10 full cycles.

**[Re-score 90 recorded trials and test the Rust port](docs/replay/README.md)** · In Rust trial 4, the drone held and rearmed but failed recovery. The audit preserves that distinction. A second check generates synthetic PyTorch networks and compares their exported outputs with Rust on CPU.

## Limitations

- Simulation only. No real drone, no real contact or camera data.
- SITL covers a 65° plate; 55–70° is the range sampled in the GPU simulator.
- The Rust node has a SITL log at 1.5 m/s only (10 trials). Larger batches (0, 1.5, 3 m/s) used the Python node.
- The public trial table supports rescoring. Recreating trained-network parity and entire flights requires the original checkpoints and logs.
- 10–20 SITL trials per setting is a small sample; see the confidence intervals in `ros/README_perch_node.md`.
- Two tests that compare against an older simulator version skip on a clean clone.

## Notes

- Data paths default to `./data` from the current working directory. Set `PERCHPILOT_DATA` to reuse an existing data tree. Explicit CLI paths take precedence.
- Set `PX4_DIR`, `PX4_ROS_SETUP` or `PERCH_PYTHON` for non-default PX4, ROS 2 workspace or Python locations.
- Experiment logs, checkpoints, results and the written report are not included.
- `gz/models/x500_perch` is derived from the PX4 `x500` model; see its `LICENSE`.
