# A successful perch can still end in an incomplete cycle

In the 1.5 m/s Rust batch, trial 4 passed the touch envelope, held through rest and rearmed. It failed the recorded recovery check. That leaves **10/10 valid touches and 9/10 completed cycles**. The trial record identifies the failed stage. Establishing why recovery failed requires more evidence.

## Re-score the recorded simulations

Run `python ros/cycle_audit.py` with NumPy installed. The [90 compact trial records](trials.jsonl) preserve all seven main batches reported in [Results](../RESULTS.md). The [audit](../../ros/cycle_audit.py) checks each trial ID and cart speed, applies the original touch envelope to six contact measurements and reconstructs the decision flags. Every batch uses a 65° plate. The groups use different configurations and trial histories. Comparing languages by subtracting the rows would confound those differences.

| Batch | Speed (m/s) | Touch passed | Held | Full cycle | 95% Wilson interval for cycle rate |
|---|---:|---:|---:|---:|---:|
| main_v0 | 0 | 20/20 | 19 | 19/20 | 76.4–99.1% |
| main_v15 | 1.5 | 20/20 | 20 | 20/20 | 83.9–100% |
| main_v3 | 3 | 8/10 | 8 | 8/10 | 49.0–94.3% |
| main_p2y_v0 | 0 | 10/10 | 10 | 10/10 | 72.3–100% |
| main_p2y_v15 | 1.5 | 10/10 | 10 | 10/10 | 72.3–100% |
| main_p2y_v3 | 3 | 10/10 | 10 | 10/10 | 72.3–100% |
| main_rust_v15 | 1.5 | 10/10 | 10 | 9/10 | 59.6–98.2% |

Touch acceptance uses alignment, normal and tangential speed, angular speed and pad coordinates. The original main_v batches use center-of-gravity velocities. The p2y and Rust batches use pad velocities. A successful perch requires a valid touch, a confirmed hold and no crash. Cycle completion additionally requires rearming and recovery. The raw hold and recovery flags come from the evaluator. The public table cannot reconstruct the underlying sensor time series.

Of 90 trials, 87 recorded a motor cut. All 87 have a confirmed hold. Three other trials have no post-cut measurement. Their null values are essential when reporting false-safe counts. The intervals describe small batches of simulated trials. They do not establish a field reliability rate.

## Check the inference port from a clean clone

Run after installing the CPU test dependencies, PyTorch and the Rust toolchain. The fixtures use untrained networks with seeded weights and random inputs. They exercise normalization, a nontrivial channel mask, temperature scaling, the weight exporter and the Rust kernels. CI runs the same comparison. Each shape uses 1,000 observations and 1,000 windows of 80 sensor readings.

~~~sh
export PERCH_SYNTHETIC="$(mktemp -d)"
PYTHONPATH=.:ros:q2 python ros/synthetic_parity.py "$PERCH_SYNTHETIC"
cargo test --manifest-path rs/Cargo.toml --release --locked --test parity synthetic_weights_parity -- --ignored --nocapture
~~~

The synthetic test checks both 28/11 and 55/13 observation/channel configurations with a 1e-5 absolute tolerance, including the predicted margin. The largest observed error on this run was 5.07e-7.

I also regenerated the trained fixtures locally and ran [the full comparison](../RESULTS.md#parity-needs-the-local-checkpoint-and-sitl-log). On stored SITL inputs, the largest absolute action difference was 2.593e-6. Random inputs reached 5.007e-6. Across seven scripted scenarios, phase transitions and decisions matched exactly. The largest command difference was 1.090e-5. Original checkpoints and full logs remain local. These checks compare software outputs and do not measure physical flight.
