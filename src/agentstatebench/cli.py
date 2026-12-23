"""Command-line interface for AgentStateBench."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .adapters.factory import available_adapters, build_adapter
from .adapters.validation import require_valid_adapter
from .config import load_config, select_scenarios, write_default_config
from .models import StateSnapshot, TestCategory
from .quality import evaluate_quality_gate, evaluate_saved_quality_gate
from .reporting.baseline import compare_baseline
from .reporting.console import render_text
from .reporting.csv import render_csv
from .reporting.filtering import filter_report
from .reporting.history import list_history, load_history, save_history, summarize_trends
from .reporting.html import render_html
from .reporting.json import read_json_report, write_json_report
from .reporting.jsonl import records_from_dict
from .reporting.junit import render_junit
from .reporting.markdown import render_markdown
from .reporting.validation import validate_report
from .runner import BenchmarkRunner


def _parse_category_thresholds(values: Sequence[str]) -> dict[str, float]:
    thresholds: dict[str, float] = {}
    for value in values:
        category, separator, threshold_text = value.partition("=")
        category = category.strip()
        if not separator or not category or not threshold_text.strip():
            raise ValueError(
                f"category threshold must use CATEGORY=RATE syntax: {value!r}"
            )
        try:
            threshold = float(threshold_text)
        except ValueError as exc:
            raise ValueError(f"invalid category threshold: {value!r}") from exc
        if not 0 <= threshold <= 1:
            raise ValueError(f"category threshold for {category!r} must be between 0 and 1")
        thresholds[category] = threshold
    return thresholds


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentstatebench",
        description="Reliability and portability testing for stateful AI agents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="create a starter benchmark config")
    init_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    init_parser.add_argument("--force", action="store_true", help="overwrite an existing config")

    config_parser = subparsers.add_parser("config", help="validate a benchmark config")
    config_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    config_parser.add_argument("--format", choices=("text", "json", "csv"), default="text")

    list_parser = subparsers.add_parser("list", help="list configured benchmark scenarios")
    list_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    list_parser.add_argument(
        "--category",
        choices=tuple(category.value for category in TestCategory),
    )
    list_parser.add_argument("--scenario", dest="scenario_ids", action="append", default=[])
    list_parser.add_argument("--tag", dest="tags", action="append", default=[])
    list_parser.add_argument(
        "--exclude-scenario", dest="excluded_scenario_ids", action="append", default=[]
    )
    list_parser.add_argument(
        "--exclude-tag", dest="excluded_tags", action="append", default=[]
    )
    list_parser.add_argument("--format", choices=("text", "json", "csv"), default="text")

    test_parser = subparsers.add_parser("test", help="run source-versus-target scenarios")
    test_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    test_parser.add_argument("--output", default="reports/benchmark.json")
    test_parser.add_argument(
        "--category",
        choices=tuple(category.value for category in TestCategory),
        help="run only scenarios in this category",
    )
    test_parser.add_argument(
        "--scenario",
        dest="scenario_ids",
        action="append",
        default=[],
        help="run a scenario by id; repeat for multiple ids",
    )
    test_parser.add_argument(
        "--tag",
        dest="tags",
        action="append",
        default=[],
        help="run scenarios containing this tag; repeat to require multiple tags",
    )
    test_parser.add_argument(
        "--exclude-scenario",
        dest="excluded_scenario_ids",
        action="append",
        default=[],
        help="skip a scenario by id; repeat for multiple ids",
    )
    test_parser.add_argument(
        "--exclude-tag",
        dest="excluded_tags",
        action="append",
        default=[],
        help="skip scenarios containing this tag; repeat for multiple tags",
    )
    test_parser.add_argument(
        "--history",
        help="also archive the report in this directory",
    )
    test_parser.add_argument(
        "--min-pass-rate",
        type=float,
        help="fail if the passed-scenario ratio is below this value (0 to 1)",
    )
    test_parser.add_argument(
        "--max-failures",
        type=int,
        help="fail if more than this number of scenarios fail",
    )
    test_parser.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="fail the quality gate when warning issues are present",
    )
    test_parser.add_argument(
        "--category-threshold",
        dest="category_thresholds",
        action="append",
        default=[],
        metavar="CATEGORY=RATE",
        help="require this minimum pass rate for a category; repeat as needed",
    )
    test_parser.add_argument(
        "--dry-run-migration",
        action="store_true",
        help="report state changes without importing state into the target",
    )
    test_parser.add_argument(
        "--redact-memory",
        dest="redact_memory",
        action="append",
        default=[],
        help="redact this memory key in saved reports; repeat for multiple keys",
    )
    test_parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="run every selected scenario this many times",
    )
    test_parser.add_argument(
        "--isolate-scenarios",
        action="store_true",
        help="restore each adapter to its post-migration state before every scenario",
    )
    test_parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="stop after the first failed scenario comparison",
    )
    test_parser.add_argument(
        "--quiet",
        action="store_true",
        help="suppress normal benchmark and quality-gate output",
    )
    test_parser.add_argument(
        "--format",
        choices=("text", "json", "jsonl", "csv", "markdown", "junit", "html"),
        default="text",
        help="format for normal command output",
    )
    test_parser.add_argument("--baseline", help="compare the new report with this baseline")
    test_parser.add_argument(
        "--baseline-history",
        default="reports/history",
        help="history directory used when --baseline is 'latest'",
    )
    test_parser.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="fail when the baseline comparison detects a regression",
    )

    report_parser = subparsers.add_parser("report", help="render a saved benchmark report")
    report_parser.add_argument("path", nargs="?", default="reports/benchmark.json")
    report_parser.add_argument(
        "--format",
        choices=("text", "json", "jsonl", "csv", "html", "markdown", "junit"),
        default="text",
    )
    report_parser.add_argument(
        "--output", help="write the rendered report to this path; use '-' for stdout"
    )
    report_parser.add_argument("--baseline", help="compare this report with a baseline JSON report")
    report_parser.add_argument(
        "--baseline-history",
        default="reports/history",
        help="history directory used when --baseline is 'latest'",
    )
    report_parser.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="return a failing exit code when the baseline comparison regresses",
    )
    report_parser.add_argument(
        "--category",
        choices=tuple(category.value for category in TestCategory),
    )
    report_parser.add_argument("--status", choices=("passed", "failed"))
    report_parser.add_argument("--limit", type=int, help="render at most this many scenarios")
    report_parser.add_argument(
        "--sort",
        choices=("scenario", "category", "status", "source-latency", "target-latency"),
    )
    report_parser.add_argument("--scenario", dest="scenario_ids", action="append", default=[])
    report_parser.add_argument("--tag", dest="tags", action="append", default=[])
    report_parser.add_argument(
        "--exclude-scenario", dest="excluded_scenario_ids", action="append", default=[]
    )
    report_parser.add_argument(
        "--exclude-tag", dest="excluded_tags", action="append", default=[]
    )

    validate_parser = subparsers.add_parser(
        "validate-report", help="validate a saved benchmark report"
    )
    validate_parser.add_argument("path", nargs="?", default="reports/benchmark.json")
    validate_parser.add_argument("--format", choices=("text", "json"), default="text")
    validate_parser.add_argument(
        "--strict", action="store_true", help="require a passed report with no issues"
    )

    compare_parser = subparsers.add_parser(
        "compare", help="compare a current report with a baseline report"
    )
    compare_parser.add_argument("current")
    compare_parser.add_argument("baseline")
    compare_parser.add_argument(
        "--format", choices=("text", "json", "jsonl", "csv", "markdown"), default="text"
    )
    compare_parser.add_argument("--fail-on-regression", action="store_true")
    compare_parser.add_argument(
        "--category-threshold",
        dest="category_thresholds",
        action="append",
        default=[],
        metavar="CATEGORY=RATE",
        help="require this minimum current pass rate for a category; repeat as needed",
    )

    state_parser = subparsers.add_parser(
        "export-state", help="export configured adapter state as JSON"
    )
    state_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    state_parser.add_argument("--adapter", choices=("source", "target"), default="source")
    state_parser.add_argument("--output", default="reports/state.json")
    state_parser.add_argument("--redact-memory", action="append", default=[])
    state_parser.add_argument(
        "--component",
        dest="components",
        action="append",
        choices=("memories", "permissions", "tools"),
        default=[],
    )

    import_state_parser = subparsers.add_parser(
        "import-state", help="import a JSON state snapshot into an adapter"
    )
    import_state_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    import_state_parser.add_argument("state_path")
    import_state_parser.add_argument("--adapter", choices=("source", "target"), default="target")
    import_state_parser.add_argument(
        "--component",
        dest="components",
        action="append",
        choices=("memories", "permissions", "tools"),
        default=[],
    )

    quality_parser = subparsers.add_parser("quality", help="evaluate a saved report quality gate")
    quality_parser.add_argument("path", nargs="?", default="reports/benchmark.json")
    quality_parser.add_argument("--min-pass-rate", type=float)
    quality_parser.add_argument("--max-failures", type=int)
    quality_parser.add_argument("--fail-on-warning", action="store_true")
    quality_parser.add_argument(
        "--category-threshold",
        dest="category_thresholds",
        action="append",
        default=[],
        metavar="CATEGORY=RATE",
        help="require this minimum pass rate for a category; repeat as needed",
    )
    quality_parser.add_argument("--format", choices=("text", "json", "csv"), default="text")

    history_parser = subparsers.add_parser("history", help="list archived benchmark reports")
    history_parser.add_argument("path", nargs="?", default="reports/history")
    history_parser.add_argument("--limit", type=int, default=10)
    history_parser.add_argument(
        "--format", choices=("text", "json", "csv", "markdown"), default="text"
    )
    history_parser.add_argument("--status", choices=("passed", "failed"))
    history_parser.add_argument("--project", help="only include this project name")
    history_parser.add_argument("--run-id", help="only include this benchmark run ID")
    history_parser.add_argument(
        "--trends",
        action="store_true",
        help="include pass-rate and p95 latency trend summaries",
    )

    doctor_parser = subparsers.add_parser("doctor", help="validate configured adapters")
    doctor_parser.add_argument("path", nargs="?", default="agentstatebench.json")
    doctor_parser.add_argument("--format", choices=("text", "json", "csv"), default="text")

    demo_parser = subparsers.add_parser(
        "demo", help="run the local benchmark demo and render an HTML report"
    )
    demo_parser.add_argument("path", nargs="?", default="examples/local-benchmark.json")
    demo_parser.add_argument("--output", default="reports/demo.json")
    demo_parser.add_argument("--html-output", default="reports/demo.html")
    demo_parser.add_argument(
        "--history",
        help="also archive the demo report in this directory",
    )

    return parser


def _init(args: argparse.Namespace) -> int:
    path = write_default_config(args.path, force=args.force)
    print(f"Created benchmark config: {path}")
    return 0


def _config(args: argparse.Namespace) -> int:
    config = load_config(args.path)
    if args.format == "json":
        print(
            json.dumps(
                {
                    "path": args.path,
                    "project": config.project,
                    "schema_version": config.schema_version,
                    "migration_components": list(config.migration_components),
                    "source_type": config.source.get("type", "mock"),
                    "target_type": config.target.get("type", "mock"),
                    "scenarios": [
                        {
                            "id": scenario.id,
                            "category": scenario.category.value,
                            "description": scenario.description,
                            "tags": list(scenario.tags),
                        }
                        for scenario in config.scenarios
                    ],
                },
                indent=2,
            )
        )
        return 0
    if args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(["id", "category", "description", "tags"])
        for scenario in config.scenarios:
            writer.writerow(
                [
                    scenario.id,
                    scenario.category.value,
                    scenario.description or "",
                    ",".join(scenario.tags),
                ]
            )
        return 0
    print(f"Valid configuration: {args.path}")
    print(f"Schema version: {config.schema_version}")
    print(f"Project: {config.project}")
    print(f"Scenarios: {len(config.scenarios)}")
    return 0


def _list(args: argparse.Namespace) -> int:
    config = load_config(args.path)
    scenarios = select_scenarios(
        config.scenarios,
        category=args.category,
        scenario_ids=tuple(args.scenario_ids),
        tags=tuple(args.tags),
        exclude_scenario_ids=tuple(args.excluded_scenario_ids),
        exclude_tags=tuple(args.excluded_tags),
    )
    if args.format == "json":
        print(
            json.dumps(
                [
                    {
                        "id": scenario.id,
                        "category": scenario.category.value,
                        "description": scenario.description,
                        "tags": list(scenario.tags),
                    }
                    for scenario in scenarios
                ],
                indent=2,
            )
        )
        return 0
    if args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(["id", "category", "description", "tags"])
        for scenario in scenarios:
            writer.writerow(
                [
                    scenario.id,
                    scenario.category.value,
                    scenario.description or "",
                    ",".join(scenario.tags),
                ]
            )
        return 0
    print(f"Scenarios in {args.path}: {len(scenarios)}")
    for scenario in scenarios:
        tags = f" tags={','.join(scenario.tags)}" if scenario.tags else ""
        description = f" - {scenario.description}" if scenario.description else ""
        print(f"- {scenario.id} ({scenario.category.value}){tags}{description}")
    return 0


def _test(args: argparse.Namespace) -> int:
    category_thresholds = _parse_category_thresholds(args.category_thresholds)
    config = load_config(args.path)
    scenarios = select_scenarios(
        config.scenarios,
        category=args.category,
        scenario_ids=tuple(args.scenario_ids),
        tags=tuple(args.tags),
        exclude_scenario_ids=tuple(args.excluded_scenario_ids),
        exclude_tags=tuple(args.excluded_tags),
    )
    source = build_adapter(config.source, name="source")
    target = build_adapter(config.target, name="target")
    report = BenchmarkRunner(
        source,
        target,
        scenarios,
        project=config.project,
        migration_components=config.migration_components,
        apply_migration=not args.dry_run_migration,
        dry_run=args.dry_run_migration,
        repeat=args.repeat,
        isolate_scenarios=args.isolate_scenarios,
        fail_fast=args.fail_fast,
    ).run()
    redact_memory_keys = tuple(args.redact_memory)
    streamed_output = args.output == "-"
    output_path = None
    if streamed_output:
        print(json.dumps(report.to_dict(redact_memory_keys=redact_memory_keys), indent=2))
    else:
        output_path = write_json_report(
            report,
            args.output,
            redact_memory_keys=redact_memory_keys,
        )
    gate_passed, gate_reasons = evaluate_quality_gate(
        report,
        min_pass_rate=args.min_pass_rate,
        max_failures=args.max_failures,
        fail_on_warning=args.fail_on_warning,
        category_thresholds=category_thresholds,
    )
    gate_requested = (
        args.min_pass_rate is not None
        or args.max_failures is not None
        or args.fail_on_warning
        or bool(category_thresholds)
    )
    baseline_comparison = None
    if args.baseline:
        baseline_path = args.baseline
        if args.baseline == "latest":
            history_paths = list_history(args.baseline_history)
            if not history_paths:
                raise FileNotFoundError(
                    f"No benchmark history found in {args.baseline_history}"
                )
            baseline_path = history_paths[0]
        baseline_comparison = compare_baseline(
            report.to_dict(),
            read_json_report(baseline_path),
            category_thresholds=category_thresholds,
        )
    if not args.quiet and not streamed_output:
        report_data = report.to_dict(redact_memory_keys=redact_memory_keys)
        if baseline_comparison is not None:
            report_data["baseline_comparison"] = baseline_comparison
        if gate_requested:
            report_data["quality_gate"] = {
                "passed": gate_passed,
                "reasons": list(gate_reasons),
                "category_thresholds": category_thresholds,
            }
        if args.format == "json":
            print(json.dumps(report_data, indent=2))
        elif args.format == "jsonl":
            for record in records_from_dict(report_data):
                print(json.dumps(record, separators=(",", ":")))
        elif args.format == "csv":
            print(render_csv(report_data), end="")
        elif args.format == "markdown":
            print(render_markdown(report_data), end="")
        elif args.format == "junit":
            print(render_junit(report_data), end="")
        elif args.format == "html":
            print(render_html(report_data), end="")
        else:
            print(render_text(report_data))
            print(f"\nSaved JSON report: {output_path}")
    if args.history:
        history_path = save_history(
            report,
            args.history,
            redact_memory_keys=redact_memory_keys,
        )
        if not args.quiet and not streamed_output and args.format == "text":
            print(f"Archived report: {history_path}")
    if gate_requested:
        if not args.quiet and not streamed_output and args.format == "text":
            print(f"\nQuality gate: {'PASSED' if gate_passed else 'FAILED'}")
            for reason in gate_reasons:
                print(f"  - {reason}")
    regression_passed = baseline_comparison is None or baseline_comparison["passed"]
    if args.fail_on_regression and not regression_passed:
        return 1
    return 0 if report.passed and gate_passed else 1


def _demo(args: argparse.Namespace) -> int:
    test_args = [
        "test",
        args.path,
        "--output",
        args.output,
        "--min-pass-rate",
        "1",
        "--max-failures",
        "0",
    ]
    if args.history:
        test_args.extend(("--history", args.history))
    status = main(test_args)
    if status != 0:
        return status

    status = main(["validate-report", args.output, "--strict"])
    if status != 0:
        return status

    status = main(
        [
            "report",
            args.output,
            "--format",
            "html",
            "--output",
            args.html_output,
        ]
    )
    if status != 0:
        return status

    print(f"\nDemo complete.\nJSON report: {args.output}\nHTML report: {args.html_output}")
    return 0


def _report(args: argparse.Namespace) -> int:
    report = read_json_report(args.path)
    baseline_comparison = None
    if args.baseline:
        baseline_path = args.baseline
        if args.baseline == "latest":
            history_paths = list_history(args.baseline_history)
            if not history_paths:
                raise FileNotFoundError(
                    f"No benchmark history found in {args.baseline_history}"
                )
            baseline_path = history_paths[0]
        baseline_comparison = compare_baseline(report, read_json_report(baseline_path))
        report = dict(report)
        report["baseline_comparison"] = baseline_comparison
    if (
        args.category
        or args.status
        or args.limit is not None
        or args.sort
        or args.scenario_ids
        or args.tags
        or args.excluded_scenario_ids
        or args.excluded_tags
    ):
        report = filter_report(
            report,
            category=args.category,
            status=args.status,
            limit=args.limit,
            sort_by=args.sort,
            scenario_ids=tuple(args.scenario_ids),
            tags=tuple(args.tags),
            exclude_scenario_ids=tuple(args.excluded_scenario_ids),
            exclude_tags=tuple(args.excluded_tags),
        )
    if args.format == "json":
        rendered = json.dumps(report, indent=2)
        if args.output and args.output != "-":
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered + "\n", encoding="utf-8")
            print(f"Saved JSON report: {output_path}")
        else:
            print(rendered)
    elif args.format == "jsonl":
        rendered = "".join(
            json.dumps(record, separators=(",", ":")) + "\n"
            for record in records_from_dict(report)
        )
        if args.output == "-":
            print(rendered, end="")
        else:
            output_path = Path(args.output or "reports/benchmark.jsonl")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
            print(f"Saved JSONL report: {output_path}")
    elif args.format == "csv":
        rendered = render_csv(report)
        if args.output == "-":
            print(rendered, end="")
        else:
            output_path = Path(args.output or "reports/benchmark.csv")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
            print(f"Saved CSV report: {output_path}")
    elif args.format == "html":
        rendered = render_html(report)
        if args.output == "-":
            print(rendered, end="")
        else:
            output_path = Path(args.output or "reports/benchmark.html")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
            print(f"Saved HTML report: {output_path}")
    elif args.format == "markdown":
        rendered = render_markdown(report)
        if args.output and args.output != "-":
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
            print(f"Saved Markdown report: {output_path}")
        else:
            print(rendered, end="")
    elif args.format == "junit":
        rendered = render_junit(report)
        if args.output and args.output != "-":
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
            print(f"Saved JUnit report: {output_path}")
        else:
            print(rendered, end="")
    else:
        print(render_text(report))
    if args.fail_on_regression and baseline_comparison and not baseline_comparison["passed"]:
        return 1
    return 0


def _validate_report(args: argparse.Namespace) -> int:
    report = read_json_report(args.path)
    errors = validate_report(report, strict=args.strict)
    if args.format == "json":
        print(json.dumps({"valid": not errors, "errors": list(errors)}, indent=2))
    elif errors:
        print(f"Invalid report: {args.path}")
        for error in errors:
            print(f"  - {error}")
    else:
        print(f"Valid report: {args.path}")
    return 0 if not errors else 1


def _compare(args: argparse.Namespace) -> int:
    category_thresholds = _parse_category_thresholds(args.category_thresholds)
    comparison = compare_baseline(
        read_json_report(args.current),
        read_json_report(args.baseline),
        category_thresholds=category_thresholds,
    )
    if args.format == "json":
        print(json.dumps(comparison, indent=2))
    elif args.format == "jsonl":
        print(
            json.dumps(
                {"record_type": "summary", **comparison},
                separators=(",", ":"),
            )
        )
        for delta in comparison.get("category_deltas", []):
            print(
                json.dumps(
                    {"record_type": "category_delta", **delta},
                    separators=(",", ":"),
                )
            )
    elif args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(
            [
                "passed",
                "baseline_status",
                "current_pass_rate",
                "baseline_pass_rate",
                "regressions",
                "new_failures",
                "fixed_failures",
            ]
        )
        writer.writerow(
            [
                comparison["passed"],
                comparison["baseline_status"],
                comparison["current"]["pass_rate"],
                comparison["baseline"]["pass_rate"],
                "; ".join(comparison["regressions"]),
                "; ".join(comparison["new_failures"]),
                "; ".join(comparison["fixed_failures"]),
            ]
        )
    elif args.format == "markdown":
        print("# Baseline comparison")
        print("")
        print(f"**Status:** {'PASSED' if comparison['passed'] else 'REGRESSION'}")
        print(f"**Current pass rate:** {comparison['current']['pass_rate']:.3f}")
        print(f"**Baseline pass rate:** {comparison['baseline']['pass_rate']:.3f}")
        print("")
        print("| Category | Baseline failed | Current failed | Delta |")
        print("| --- | ---: | ---: | ---: |")
        for delta in comparison.get("category_deltas", []):
            print(
                f"| {delta['category']} | {delta['baseline_failed']} | "
                f"{delta['current_failed']} | {delta['delta']} |"
            )
        for regression in comparison["regressions"]:
            print(f"- Regression: {regression}")
    else:
        print(f"Baseline: {'PASSED' if comparison['passed'] else 'FAILED'}")
        print(f"Regressions: {len(comparison['regressions'])}")
        print(f"New failures: {len(comparison['new_failures'])}")
        print(f"Fixed failures: {len(comparison['fixed_failures'])}")
        for regression in comparison["regressions"]:
            print(f"  - {regression}")
    if args.fail_on_regression and not comparison["passed"]:
        return 1
    return 0


def _export_state(args: argparse.Namespace) -> int:
    config = load_config(args.path)
    adapter_config = config.source if args.adapter == "source" else config.target
    adapter = build_adapter(adapter_config, name=args.adapter)
    try:
        state = adapter.export_state()
        components = tuple(args.components) or ("memories", "permissions", "tools")
        selected_state = StateSnapshot(
            memories=state.memories if "memories" in components else {},
            permissions=state.permissions if "permissions" in components else (),
            tools=state.tools if "tools" in components else (),
        )
        data = {
            "project": config.project,
            "adapter": args.adapter,
            "components": list(components),
            "state": selected_state.to_dict(redact_memory_keys=tuple(args.redact_memory)),
        }
    finally:
        close = getattr(adapter, "close", None)
        if callable(close):
            close()
    rendered = json.dumps(data, indent=2) + "\n"
    if args.output == "-":
        print(rendered, end="")
    else:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
        print(f"Saved state JSON: {output_path}")
    return 0


def _quality(args: argparse.Namespace) -> int:
    report = read_json_report(args.path)
    category_thresholds = _parse_category_thresholds(args.category_thresholds)
    passed, reasons = evaluate_saved_quality_gate(
        report,
        min_pass_rate=args.min_pass_rate,
        max_failures=args.max_failures,
        fail_on_warning=args.fail_on_warning,
        category_thresholds=category_thresholds,
    )
    if args.format == "json":
        print(
            json.dumps(
                {
                    "passed": passed,
                    "reasons": list(reasons),
                    "thresholds": {
                        "min_pass_rate": args.min_pass_rate,
                        "max_failures": args.max_failures,
                        "fail_on_warning": args.fail_on_warning,
                        "category_thresholds": category_thresholds,
                    },
                },
                indent=2,
            )
        )
    elif args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(["passed", "reasons"])
        writer.writerow([passed, "; ".join(reasons)])
    else:
        print(f"Quality gate: {'PASSED' if passed else 'FAILED'}")
        for reason in reasons:
            print(f"  - {reason}")
    return 0 if passed else 1


def _import_state(args: argparse.Namespace) -> int:
    config = load_config(args.path)
    state_data = json.loads(Path(args.state_path).read_text(encoding="utf-8"))
    state_values = state_data.get("state", state_data)
    if not isinstance(state_values, dict):
        raise ValueError("State JSON must contain a state object")
    memories = state_values.get("memories", {})
    permissions = state_values.get("permissions", [])
    tools = state_values.get("tools", [])
    if not isinstance(memories, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in memories.items()
    ):
        raise ValueError("State memories must be an object with string keys and values")
    if not all(isinstance(item, str) for item in (*permissions, *tools)):
        raise ValueError("State permissions and tools must contain only strings")
    state = StateSnapshot(
        memories=dict(memories),
        permissions=tuple(permissions),
        tools=tuple(tools),
    )
    adapter_config = config.source if args.adapter == "source" else config.target
    adapter = build_adapter(adapter_config, name=args.adapter)
    components = tuple(args.components) or ("memories", "permissions", "tools")
    try:
        adapter.import_state(state, components)
        print(
            json.dumps(
                {
                    "adapter": args.adapter,
                    "components": list(components),
                    "fingerprint": adapter.export_state().fingerprint(),
                },
                indent=2,
            )
        )
    finally:
        close = getattr(adapter, "close", None)
        if callable(close):
            close()
    return 0


def _history(args: argparse.Namespace) -> int:
    if args.limit < 1:
        raise ValueError("history --limit must be at least 1")
    if args.trends and args.format == "csv":
        raise ValueError("history --trends supports text, json, or markdown output")
    paths = []
    for path in list_history(args.path):
        report = load_history(path)
        if args.status and report.get("status") != args.status:
            continue
        if args.project and report.get("project") != args.project:
            continue
        if args.run_id and report.get("run_id") != args.run_id:
            continue
        paths.append(path)
        if len(paths) == args.limit:
            break
    if not paths:
        if args.format == "json":
            if args.trends:
                print(json.dumps({"entries": [], "trends": summarize_trends(())}, indent=2))
            else:
                print("[]")
        elif args.format == "csv":
            writer = csv.writer(sys.stdout)
            writer.writerow(
                ["file", "run_id", "project", "status", "finished_at", "pass_rate"]
            )
        elif args.format == "markdown":
            print("| File | Run ID | Project | Status | Pass rate |")
            print("| --- | --- | --- | --- | ---: |")
        else:
            print(f"No benchmark history found in {args.path}")
        return 0
    entries = []
    for path in paths:
        report = load_history(path)
        entries.append(
            {
                "file": path.name,
                "run_id": report.get("run_id"),
                "project": report.get("project", "Unknown"),
                "status": report.get("status", "unknown"),
                "finished_at": report.get("finished_at"),
                "pass_rate": report.get(
                    "pass_rate",
                    (
                        report.get("summary", {}).get("passed", 0)
                        / report.get("summary", {}).get("total", 1)
                    ),
                ),
                "summary": report.get("summary", {}),
            }
        )
    trends = summarize_trends(load_history(path) for path in reversed(paths))
    if args.format == "json":
        payload = {"entries": entries, "trends": trends} if args.trends else entries
        print(json.dumps(payload, indent=2))
        return 0
    if args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(
            [
                "file",
                "run_id",
                "project",
                "status",
                "finished_at",
                "pass_rate",
                "total",
                "passed",
                "failed",
            ]
        )
        for entry in entries:
            summary = entry["summary"]
            writer.writerow(
                [
                    entry["file"],
                    entry["run_id"],
                    entry["project"],
                    entry["status"],
                    entry["finished_at"],
                    entry["pass_rate"],
                    summary.get("total", 0),
                    summary.get("passed", 0),
                    summary.get("failed", 0),
                ]
            )
        return 0
    if args.format == "markdown":
        print("| File | Run ID | Project | Status | Pass rate |")
        print("| --- | --- | --- | --- | ---: |")
        for entry in entries:
            project = str(entry["project"]).replace("|", "\\|")
            print(
                f"| {entry['file']} | {entry['run_id']} | {project} | "
                f"{str(entry['status']).upper()} | {entry['pass_rate']:.3f} |"
            )
        if args.trends:
            pass_trend = trends["pass_rate"]
            source_trend = trends["latency_ms"]["source_p95"]
            target_trend = trends["latency_ms"]["target_p95"]
            print("\n## Trends\n")
            print(f"- Runs: {trends['runs']}")
            print(
                f"- Pass rate: {pass_trend['first']:.3f} -> {pass_trend['latest']:.3f} "
                f"(change {pass_trend['change']:+.3f})"
            )
            print(
                f"- Source p95 latency: {source_trend['first']:.2f}ms -> "
                f"{source_trend['latest']:.2f}ms (change {source_trend['change']:+.2f}ms)"
            )
            print(
                f"- Target p95 latency: {target_trend['first']:.2f}ms -> "
                f"{target_trend['latest']:.2f}ms (change {target_trend['change']:+.2f}ms)"
            )
        return 0
    for path, entry in zip(paths, entries):
        report = entry
        summary = report.get("summary", {})
        print(
            f"{path.name}: {str(report.get('status', 'unknown')).upper()} "
            f"{summary.get('passed', 0)}/{summary.get('total', 0)} "
            f"{report.get('project', 'Unknown')}"
        )
    if args.trends:
        pass_trend = trends["pass_rate"]
        source_trend = trends["latency_ms"]["source_p95"]
        target_trend = trends["latency_ms"]["target_p95"]
        print(f"\nTrends across {trends['runs']} runs (oldest -> newest):")
        print(
            f"  Pass rate: {pass_trend['first']:.3f} -> {pass_trend['latest']:.3f} "
            f"(change {pass_trend['change']:+.3f})"
        )
        print(
            f"  Source p95 latency: {source_trend['first']:.2f}ms -> "
            f"{source_trend['latest']:.2f}ms (change {source_trend['change']:+.2f}ms)"
        )
        print(
            f"  Target p95 latency: {target_trend['first']:.2f}ms -> "
            f"{target_trend['latest']:.2f}ms (change {target_trend['change']:+.2f}ms)"
        )
    return 0


def _doctor(args: argparse.Namespace) -> int:
    config = load_config(args.path)
    source = build_adapter(config.source, name="source")
    target = build_adapter(config.target, name="target")
    try:
        require_valid_adapter(source)
        require_valid_adapter(target)
        adapter_data = {}
        for label, adapter in (("source", source), ("target", target)):
            state = adapter.export_state()
            adapter_data[label] = {
                "name": adapter.name,
                "memories": len(state.memories),
                "permissions": len(state.permissions),
                "tools": len(state.tools),
                "fingerprint": state.fingerprint(),
            }
        if args.format == "json":
            print(
                json.dumps(
                    {
                        "config": args.path,
                        "registered_adapters": list(available_adapters()),
                        "adapters": adapter_data,
                    },
                    indent=2,
                )
            )
            return 0
        if args.format == "csv":
            writer = csv.writer(sys.stdout)
            writer.writerow(["adapter", "name", "memories", "permissions", "tools", "fingerprint"])
            for label, data in adapter_data.items():
                writer.writerow(
                    [
                        label,
                        data["name"],
                        data["memories"],
                        data["permissions"],
                        data["tools"],
                        data["fingerprint"],
                    ]
                )
            return 0
        print(f"Valid configuration: {args.path}")
        print(f"Registered adapters: {', '.join(available_adapters())}")
        for label, data in adapter_data.items():
            print(
                f"{label}: {data['name']} "
                f"memories={data['memories']} permissions={data['permissions']} "
                f"tools={data['tools']}"
            )
        return 0
    finally:
        for adapter in (source, target):
            close = getattr(adapter, "close", None)
            if callable(close):
                close()


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    handlers = {
        "init": _init,
        "config": _config,
        "list": _list,
        "test": _test,
        "demo": _demo,
        "report": _report,
        "validate-report": _validate_report,
        "compare": _compare,
        "export-state": _export_state,
        "quality": _quality,
        "import-state": _import_state,
        "history": _history,
        "doctor": _doctor,
    }
    try:
        return handlers[args.command](args)
    except (FileExistsError, FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

