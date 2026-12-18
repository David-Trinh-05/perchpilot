"""Create deterministic, untrained cross-language inference fixtures on CPU."""
import argparse
import json
from pathlib import Path

import torch

from export_policy import actor_from_state_dict, make_meta
from export_weights import export
from q2.belief_net import BeliefNet
from rl.ppo import ActorCritic


def write_case(root, name, model, meta, x):
    run = root / "source" / name
    run.mkdir(parents=True, exist_ok=True)
    source = run / "best.pt"
    torch.save(model.state_dict(), source)
    (run / f"{name}.json").write_text(json.dumps(meta))
    export(source, name, root / name)
    with torch.inference_mode():
        y = model.eval()(x)
    torch.cat((x.flatten(1), y), dim=1).numpy().astype("<f4").tofile(root / f"{name}_synthetic.f32")


def generate(out):
    torch.set_num_threads(1)
    torch.manual_seed(709)
    for n, c in ((28, 11), (55, 13)):
        directory = out / f"{n}-{c}"
        actor = ActorCritic(n, 4)
        actor.norm.mean.normal_()
        actor.norm.var.uniform_(0.2, 2.)
        policy = actor_from_state_dict(actor.state_dict())
        write_case(directory, "policy", policy, make_meta(n), torch.randn(1000, n) * 4)
        belief = BeliefNet(torch.randn(c), torch.rand(c) + 0.2, drop=("phase",))
        belief.temp.fill_(1.4)
        write_case(directory, "belief", belief, {"synthetic": True}, torch.randn(1000, 80, c))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    generate(parser.parse_args().out)
