"""The `janus` command: score one change from a file, or check a rules file before it is used."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from .risk import BadRules, Change, assess, load

LEVELS = ("low", "medium", "high")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="janus", description="How risky is this change, right now?")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("assess", help="score one change. Exits 2 when the level reaches --fail-at")
    one.add_argument("change", help="a JSON file that describes the change, or - to read it from standard input")
    one.add_argument("--rules", help="the rules file. Leave out to use the default pack")
    one.add_argument("--fail-at", choices=LEVELS[1:], help="exit 2 at this level or above, to stop a pipeline")
    one.add_argument("--json", action="store_true", help="print the answer as JSON")
    validate = commands.add_parser("validate", help="check a rules file; exits 1 when it is not valid")
    validate.add_argument("file", nargs="?", help="the rules file. Leave out to check the default pack")
    args = parser.parse_args(argv)

    name = getattr(args, "rules", None) or getattr(args, "file", None)
    try:
        rules = load(name)
    except BadRules as why:
        print(f"{name or 'the default pack'}: NOT valid\n{why}", file=sys.stderr)
        return 1
    if args.command == "validate":
        print(f"{name or 'the default pack'}: valid. {len(rules.tools)} tools, {len(rules.sensitive)} sensitive patterns, "
              f"{len(rules.freezes)} freezes. Medium from {rules.medium_from}, high from {rules.high_from}.")  # fmt: skip
        return 0

    try:
        text = sys.stdin.read() if args.change == "-" else Path(args.change).read_text()
        change = Change.model_validate(json.loads(text))
    except (OSError, ValueError, ValidationError) as why:
        print(f"{args.change}: not a change Janus can read\n{why}", file=sys.stderr)
        return 1
    risk = assess(change, rules)
    if args.json:
        print(risk.model_dump_json(indent=2))
    else:
        print(f"{risk.level} risk, {risk.score} of 100")
        for reason in risk.reasons:
            print(f"  +{reason.points:<3} {reason.why}")
    return 2 if args.fail_at and LEVELS.index(risk.level) >= LEVELS.index(args.fail_at) else 0


if __name__ == "__main__":
    sys.exit(main())
