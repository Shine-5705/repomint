"""reward = 0.0 if any pass_to_pass test does not pass; otherwise the share of fail_to_pass tests that pass."""
import json
import sys


def load(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except Exception:
        return {}


def passed(results, nid):
    return results.get(nid, {}).get("outcome") == "passed"


def main():
    feat_path, reg_path, f2p_path, p2p_path = sys.argv[1:5]
    f2p = json.load(open(f2p_path))
    p2p = json.load(open(p2p_path))
    feat, reg = load(feat_path), load(reg_path)
    broken = [n for n in p2p if not passed(reg, n)]
    ok = [n for n in f2p if passed(feat, n)]
    print(f"feature tests passing: {len(ok)}/{len(f2p)}; regression tests not passing: {len(broken)}/{len(p2p)}",
          file=sys.stderr)
    if broken:
        print("0.0")
        print(f"e.g. {broken[:5]}", file=sys.stderr)
        return
    print(f"{len(ok) / len(f2p):.4f}" if f2p else "0.0")


main()
