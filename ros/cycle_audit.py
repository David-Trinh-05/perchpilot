"""Recompute touch and full-cycle counts from a minimal public SITL record."""
import argparse
import json
from pathlib import Path

from eval_node import TOUCH_FIELDS, score_touch, wilson

DATA = Path(__file__).resolve().parents[1] / "docs/replay/trials.jsonl"
BATCHES = {"main_v0": (20, 0.), "main_v15": (20, 1.5), "main_v3": (10, 3.),
           "main_p2y_v0": (10, 0.), "main_p2y_v15": (10, 1.5), "main_p2y_v3": (10, 3.),
           "main_rust_v15": (10, 1.5)}
FIELDS = ("trial", "speed_mps", "touch_success", "motors_off", "held", "false_safe",
          "success", "rearm_ok", "recovered", "cycle_complete")


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def extract(root):
    rows = []
    for batch in BATCHES:
        for r in read(root / batch / "trials.jsonl"):
            touch = r["touch"]
            rows.append(dict(batch=batch, crashed=r.get("crash_reason") is not None,
                             touch={k: touch[k] for k in TOUCH_FIELDS} if touch else None,
                             **{k: r[k] for k in FIELDS}))
    return rows


def verify(row):
    for k in ("touch_success", "motors_off", "success", "recovered", "cycle_complete", "crashed"):
        if type(row[k]) is not bool:
            raise ValueError(f"invalid boolean {k}")
    for k in ("held", "false_safe", "rearm_ok"):
        if row[k] is not None and type(row[k]) is not bool:
            raise ValueError(f"invalid optional flag {k}")
    if not row["motors_off"] and (row["held"] is not None or row["rearm_ok"] is not None):
        raise ValueError("unobserved hold or rearm must remain unknown")
    touch = row["touch"] is not None and score_touch(row["touch"])
    success = touch and row["held"] is True and not row["crashed"]
    cycle = success and row["rearm_ok"] is True and row["recovered"]
    false_safe = None if row["held"] is None else not row["held"]
    if (touch, success, cycle, false_safe) != tuple(row[k] for k in
            ("touch_success", "success", "cycle_complete", "false_safe")):
        raise ValueError(f'inconsistent decisions for {row["batch"]} trial {row["trial"]}')


def audit(rows):
    if set(r["batch"] for r in rows) != set(BATCHES):
        raise ValueError("unexpected batch set")
    summary = {}
    for batch, (n, speed) in BATCHES.items():
        group = [r for r in rows if r["batch"] == batch]
        if sorted(r["trial"] for r in group) != list(range(1, n+1)):
            raise ValueError(f"missing or duplicate trials for {batch}")
        for r in group:
            if r["speed_mps"] != speed:
                raise ValueError("incorrect cart speed")
            verify(r)
        counts = {k: sum(r[k] is True for r in group)
                  for k in ("touch_success", "motors_off", "held", "false_safe", "cycle_complete")}
        summary[batch] = dict(**counts, n=n, interval=wilson(counts["cycle_complete"], n),
                              incomplete=[r["trial"] for r in group if not r["cycle_complete"]])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", type=Path, help="local sitl_eval directory")
    args = parser.parse_args()
    records = extract(args.extract) if args.extract else read(DATA)
    report = audit(records)
    if args.extract:
        DATA.write_text("".join(json.dumps(r, allow_nan=False)+"\n" for r in records))
    print(json.dumps(report, indent=2))
