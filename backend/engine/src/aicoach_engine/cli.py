"""`aicoach-engine` command line (FR-6, NFR-1).

    aicoach-engine analyse <clip> [--rules PATH] [--out DIR]
    aicoach-engine eval --split tuning|evaluation [--json PATH] [--labels PATH] [--rules PATH]
    aicoach-engine bench <clip> --runs N [--rules PATH]
    aicoach-engine tune --split tuning [--fault KEY] [--labels PATH] [--rules PATH] [--cache DIR] [--report PATH]

Rules (every command): `--rules`, else `RULES_PATH`, else the default rule file
(`rules.DEFAULT_RULES_PATH`, relative to the working directory).

`analyse` prints the `AnalysisResult` JSON on stdout. Without `--out` a temp
folder is created (by the CLI, not the engine) and its path is printed on stderr.
Exit codes: 0 for a result or a rejection, 2 for an invalid rule file (and, from
argparse, for a malformed command line), 1 for any other error.

`eval` reads the clips from `EVAL_DATA_DIR` (process environment only, never
`.env`) and the labels from `--labels`, else `eval/labels.yaml` relative to the
working directory; only clips of the chosen split are opened. It prints the
report (event tolerances, SM-1..SM-6) and with `--json` also writes it as JSON.
Exit codes: 0 when every clip was scored (whether or not targets are met), 1
when a clip is missing, the engine raised on one or the JSON could not be
written, 2 when `EVAL_DATA_DIR` is unset or blank, the rules, labels or engine
environment are invalid, or `--json` points at the rule or labels file.

`bench` runs `analyse()` `--runs` times (at least 1) and prints each run's wall
time and step timings, the median and the NFR-1 verdict. Exit codes: 0, 1 on an
engine error, 2 on an invalid rule file or command line.

`tune` (Story 2.12) measures every clip of the tuning split (labels as for
`eval`, clips from `EVAL_DATA_DIR`) through a pose cache (`--cache`, else
`POSE_CACHE_DIR`, else `<temp>/aicoach-pose-cache`; refused inside a Git
working tree) and prints the events, each fault's per-clip values and its
threshold grid with the selection rule; `--fault` limits the fault sections,
`--report` also writes the text there. It never writes the rule file or the
labels. `--split evaluation` is refused with "Tuning tools never read the
evaluation split (AD-24)" before any label or clip is read.
Exit codes: 0 when every clip was measured or rejected, 1 when a clip is
missing, the engine raised on one or the report could not be written, 2 for
the evaluation split, an unset `EVAL_DATA_DIR`, invalid rules, labels or
engine environment, an unknown `--fault`, a cache inside a Git working tree,
or `--report` pointing at the rule or labels file.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from aicoach_engine import evaluation, tuning
from aicoach_engine.config import EngineConfig, EngineConfigError
from aicoach_engine.models import ModelFileError
from aicoach_engine.pipeline import analyse
from aicoach_engine.rules import DEFAULT_RULES_PATH, RulesError, RuleTable, load_rules

__all__ = ["main"]

RULES_HELP = "rule table (default: $RULES_PATH, else " + DEFAULT_RULES_PATH + ")"


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aicoach-engine", description="AIcoach swing analysis engine")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("analyse", help="analyse one clip and print the AnalysisResult JSON")
    p.add_argument("clip", help="path to the clip")
    p.add_argument("--rules", help=RULES_HELP)
    p.add_argument("--out", help="output folder for key frames (default: a new temp folder)")

    e = sub.add_parser("eval", help="score the engine on one split of the labelled clips in $EVAL_DATA_DIR")
    e.add_argument("--split", required=True, choices=("tuning", "evaluation"), help="the labelled split to run")
    e.add_argument("--json", help="also write the report as JSON to this path")
    e.add_argument("--labels", help="labels file (default: " + evaluation.DEFAULT_LABELS_PATH + ")")
    e.add_argument("--rules", help=RULES_HELP)

    b = sub.add_parser("bench", help="time analyse() on one clip against the NFR-1 limit")
    b.add_argument("clip", help="path to the clip")
    b.add_argument("--runs", type=_positive_int, required=True, help="number of runs (at least 1)")
    b.add_argument("--rules", help=RULES_HELP)

    t = sub.add_parser("tune", help="threshold grids on the tuning split (never the evaluation split)")
    t.add_argument("--split", required=True, choices=("tuning", "evaluation"), help="must be tuning (AD-24)")
    t.add_argument("--fault", help="only this fault's section (a key of rules.faults)")
    t.add_argument("--labels", help="labels file (default: " + evaluation.DEFAULT_LABELS_PATH + ")")
    t.add_argument("--rules", help=RULES_HELP)
    t.add_argument("--cache", help="pose cache folder (default: $POSE_CACHE_DIR, else <temp>/aicoach-pose-cache)")
    t.add_argument("--report", help="also write the report text to this path")
    return parser


def _write_stdout(text: str) -> None:
    sys.stdout.flush()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))  # UTF-8 whatever the console code page
        buffer.flush()
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


def _error(message: str) -> None:
    print(f"aicoach-engine: {message}", file=sys.stderr)


def _rules_path(args: argparse.Namespace) -> Path:
    return Path(args.rules or os.environ.get("RULES_PATH") or DEFAULT_RULES_PATH)


def _load_rules(args: argparse.Namespace) -> RuleTable:
    return load_rules(_rules_path(args))


def _eval(args: argparse.Namespace) -> int:
    data_dir = (os.environ.get("EVAL_DATA_DIR") or "").strip()
    if not data_dir:
        _error("EVAL_DATA_DIR is not set: point it at the folder holding the labelled clips")
        return 2
    labels_path = Path(args.labels or evaluation.DEFAULT_LABELS_PATH)
    rules_path = _rules_path(args)
    if args.json and any(Path(args.json).resolve() == p.resolve() for p in (labels_path, rules_path)):
        _error(f"refusing to write the report onto the rule or labels file: {args.json}")
        return 2
    try:
        rules = load_rules(rules_path)
        labels = evaluation.load_labels(labels_path)
        report = evaluation.run_eval(
            args.split, labels, rules, data_dir,
            on_clip=lambda name: print(f"aicoach-engine: analysing {name}", file=sys.stderr, flush=True),
        )  # fmt: skip
    except RulesError as exc:
        _error(f"invalid rule table: {exc}")
        return 2
    except evaluation.LabelsError as exc:
        _error(f"invalid labels: {exc}")
        return 2
    except EngineConfigError as exc:
        _error(f"invalid engine configuration: {exc}")
        return 2
    _write_stdout(evaluation.render(report))
    if args.json:
        try:
            Path(args.json).write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            _error(f"cannot write {args.json}: {exc.strerror or exc}")
            return 1
    return 0 if report.complete else 1


def _tune(args: argparse.Namespace) -> int:
    if args.split != "tuning":
        print(tuning.REFUSAL, file=sys.stderr)  # before any label or clip is read (AD-24)
        return 2
    data_dir = (os.environ.get("EVAL_DATA_DIR") or "").strip()
    if not data_dir:
        _error("EVAL_DATA_DIR is not set: point it at the folder holding the labelled clips")
        return 2
    labels_path = Path(args.labels or evaluation.DEFAULT_LABELS_PATH)
    rules_path = _rules_path(args)
    if args.report and any(Path(args.report).resolve() == p.resolve() for p in (labels_path, rules_path)):
        _error(f"refusing to write the report onto the rule or labels file: {args.report}")
        return 2
    try:
        rules = load_rules(rules_path)
        labels = evaluation.load_labels(labels_path)
        config = EngineConfig.from_env()
        if args.fault is not None and args.fault not in rules.faults:
            raise tuning.TuneError(f"unknown fault {args.fault!r}: expected one of {', '.join(rules.faults)}")
        cache = tuning.PoseCache(tuning.check_cache_dir(tuning.resolve_cache_dir(args.cache)), config)

        def progress(name: str, hit: bool | None) -> None:
            state = "missing" if hit is None else "cache hit" if hit else "pose computed"
            print(f"aicoach-engine: tuning {name} ({state})", file=sys.stderr, flush=True)

        report = tuning.run_tune("tuning", labels, rules, data_dir, cache, fault=args.fault, config=config,
                                 on_clip=progress)  # fmt: skip
    except tuning.EvaluationSplitError:
        print(tuning.REFUSAL, file=sys.stderr)
        return 2
    except RulesError as exc:
        _error(f"invalid rule table: {exc}")
        return 2
    except evaluation.LabelsError as exc:
        _error(f"invalid labels: {exc}")
        return 2
    except (EngineConfigError, ModelFileError) as exc:
        _error(f"invalid engine configuration: {exc}")
        return 2
    except tuning.TuneError as exc:
        _error(str(exc))
        return 2
    text = tuning.render(report)
    _write_stdout(text)
    if args.report:
        try:
            Path(args.report).write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            _error(f"cannot write {args.report}: {exc.strerror or exc}")
            return 1
    return 0 if report.complete else 1


def _bench(args: argparse.Namespace) -> int:
    try:
        rules = _load_rules(args)
        report = evaluation.bench(args.clip, rules, args.runs)
    except RulesError as exc:
        _error(f"invalid rule table: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001 - an engine error is exit 1
        _error(f"error: {exc}")
        return 1
    _write_stdout(evaluation.render_bench(report))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "eval":
        return _eval(args)
    if args.command == "bench":
        return _bench(args)
    if args.command == "tune":
        return _tune(args)
    try:
        rules = _load_rules(args)
        out_dir = args.out
        if not out_dir:
            out_dir = tempfile.mkdtemp(prefix="aicoach-")
            print(f"aicoach-engine: output folder {out_dir}", file=sys.stderr)
        result = analyse(args.clip, rules, out_dir)
    except RulesError as exc:
        _error(f"invalid rule table: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001 - the CLI reports every other error as exit 1
        _error(f"error: {exc}")
        return 1
    _write_stdout(result.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
