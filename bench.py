"""Comprehensive benchmark suite for MarkupSafe escape implementations.

Runs benchmarks across multiple scenarios comparing native Python and C
speedup implementations, with optional escape statistics collection and
structured JSON output for CI integration.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import typing as t

from markupsafe import ESCAPE_CHARS
from markupsafe import escape_with_stats

#: Benchmark scenario definitions.  Each entry is ``(name, expression,
#: description)`` where *expression* is valid Python that produces the
#: string to escape and *description* is a human-readable explanation of
#: what the scenario is testing.
SCENARIOS: list[tuple[str, str, str]] = [
    (
        "short escape",
        '"<strong>Hello, World!</strong>"',
        "Short string with HTML tags requiring escaping",
    ),
    (
        "long escape",
        '"Hello, World!" * 1000',
        "Repeated string creating a long escapable input",
    ),
    (
        "short plain",
        '"Hello, World!"',
        "Short string with no special characters",
    ),
    (
        "long plain",
        '"Hello, World!" * 1000',
        "Long string with no special characters",
    ),
    (
        "long suffix",
        '"<strong>Hello, World!</strong>" + "x" * 100_000',
        "Short escapable prefix followed by a long plain suffix",
    ),
    (
        "mixed entities",
        '"It\'s a \\"test\\" of <b>X&Y</b>"',
        "String containing all five escapable characters",
    ),
]

IMPLEMENTATIONS = ("native", "speedups")


def _collect_escape_stats(
    scenarios: list[tuple[str, str, str]],
) -> list[dict[str, t.Any]]:
    """Evaluate each scenario expression and collect escape statistics.

    Returns a list of dicts with keys *name*, *length*, *escaped_length*,
    *counts*, and *density* (ratio of escaped chars to total length).
    """
    results: list[dict[str, t.Any]] = []
    for name, expr, description in scenarios:
        value = eval(expr)  # noqa: S307 — benchmark expressions are trusted
        escaped, counts = escape_with_stats(value)
        total_escaped = sum(counts.values())
        density = total_escaped / len(value) if value else 0.0
        results.append(
            {
                "name": name,
                "description": description,
                "input_length": len(value),
                "escaped_length": len(escaped),
                "counts": counts,
                "total_escaped_chars": total_escaped,
                "density": round(density, 4),
            }
        )
    return results


def _run_pyperf_benchmark(
    name: str, expr: str, mod: str
) -> subprocess.CompletedProcess[str]:
    """Run a single pyperf timeit benchmark and return the process result."""
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pyperf",
            "timeit",
            "--name",
            f"{name} {mod}",
            "-s",
            (
                "import markupsafe\n"
                f"from markupsafe._{mod} import _escape_inner\n"
                "markupsafe._escape_inner = _escape_inner\n"
                "from markupsafe import escape\n"
                f"s = {expr}"
            ),
            "escape(s)",
        ],
        capture_output=True,
        text=True,
    )


def _print_stats_report(stats: list[dict[str, t.Any]]) -> None:
    """Print a human-readable summary of escape statistics."""
    print("\n" + "=" * 72)
    print("Escape Statistics Report")
    print("=" * 72)

    hdr = f"{'Scenario':<20} {'Input':>8} {'Escaped':>8} {'Density':>8} {'Chars Escaped'}"
    print(hdr)
    print("-" * 72)

    for entry in stats:
        chars = ", ".join(
            f"{ESCAPE_CHARS.get(c, c)}×{n}" for c, n in entry["counts"].items()
        )
        print(
            f"{entry['name']:<20} {entry['input_length']:>8} "
            f"{entry['escaped_length']:>8} {entry['density']:>7.2%} {chars}"
        )
    print()


def run_benchmarks(
    *,
    scenarios: list[tuple[str, str, str]] | None = None,
    implementations: tuple[str, ...] = IMPLEMENTATIONS,
    stats_only: bool = False,
    json_output: bool = False,
) -> dict[str, t.Any]:
    """Execute the full benchmark suite.

    Parameters
    ----------
    scenarios:
        Override the default :data:`SCENARIOS` list.
    implementations:
        Which escape implementations to benchmark (default both).
    stats_only:
        If ``True``, only collect escape statistics without running
        the timed benchmarks.
    json_output:
        If ``True``, print results as JSON to stdout.

    Returns
    -------
    dict
        A summary dict with keys *stats* and *timings*.
    """
    if scenarios is None:
        scenarios = SCENARIOS

    stats = _collect_escape_stats(scenarios)

    if not json_output:
        _print_stats_report(stats)

    timings: list[dict[str, t.Any]] = []

    if not stats_only:
        for name, expr, _desc in scenarios:
            for mod in implementations:
                start = time.monotonic()
                proc = _run_pyperf_benchmark(name, expr, mod)
                elapsed = time.monotonic() - start
                timing = {
                    "scenario": name,
                    "implementation": mod,
                    "returncode": proc.returncode,
                    "elapsed_wall": round(elapsed, 2),
                }
                timings.append(timing)
                if not json_output and proc.stdout:
                    sys.stdout.write(proc.stdout)
                if proc.returncode != 0 and not json_output:
                    sys.stderr.write(proc.stderr)

    result = {
        "stats": stats,
        "timings": timings,
        "escape_chars": ESCAPE_CHARS,
    }

    if json_output:
        print(json.dumps(result, indent=2))

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="MarkupSafe escape benchmark suite"
    )
    parser.add_argument(
        "--stats-only",
        action="store_true",
        help="Only show escape statistics, skip timed benchmarks",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output results as JSON",
    )
    parser.add_argument(
        "--impl",
        choices=["native", "speedups", "both"],
        default="both",
        help="Which implementation to benchmark (default: both)",
    )
    args = parser.parse_args()

    impls: tuple[str, ...]
    if args.impl == "both":
        impls = IMPLEMENTATIONS
    else:
        impls = (args.impl,)

    run_benchmarks(
        implementations=impls,
        stats_only=args.stats_only,
        json_output=args.json_output,
    )
