"""`aicoach-engine` command line (FR-6).

    aicoach-engine analyse <clip> [--rules PATH] [--out DIR]

Prints the `AnalysisResult` JSON on stdout. Rules: `--rules`, else `RULES_PATH`,
else the default rule file. Without `--out` a temp folder is created (by the CLI,
not the engine) and its path is printed on stderr.

Exit codes: 0 for a result or a rejection, 2 for an invalid rule file (and, from
argparse, for a malformed command line), 1 for any
other error.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections.abc import Sequence

from aicoach_engine.pipeline import analyse
from aicoach_engine.rules import DEFAULT_RULES_PATH, RulesError, load_rules

__all__ = ["main"]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aicoach-engine", description="AIcoach swing analysis engine")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("analyse", help="analyse one clip and print the AnalysisResult JSON")
    p.add_argument("clip", help="path to the clip")
    p.add_argument("--rules", help="rule table (default: $RULES_PATH, else " + DEFAULT_RULES_PATH + ")")
    p.add_argument("--out", help="output folder for key frames (default: a new temp folder)")
    return parser


def _write_stdout(text: str) -> None:
    sys.stdout.flush()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))  # JSON is UTF-8 whatever the console code page
        buffer.flush()
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        rules_path = args.rules or os.environ.get("RULES_PATH") or DEFAULT_RULES_PATH
        rules = load_rules(rules_path)
        out_dir = args.out
        if not out_dir:
            out_dir = tempfile.mkdtemp(prefix="aicoach-")
            print(f"aicoach-engine: output folder {out_dir}", file=sys.stderr)
        result = analyse(args.clip, rules, out_dir)
    except RulesError as exc:
        print(f"aicoach-engine: invalid rule table: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - the CLI reports every other error as exit 1
        print(f"aicoach-engine: error: {exc}", file=sys.stderr)
        return 1
    _write_stdout(result.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
