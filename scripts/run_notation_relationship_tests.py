"""Run notation relationship tests in bounded, parallel pytest batches."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_TEST_FILE = Path("tests/unit/pipeline/v1/specialists/test_notation_relationships.py")
_BATCH_SIZE = 6
_COLLECTION_TIMEOUT_SECONDS = 300
_BATCH_TIMEOUT_SECONDS = 360
_SUMMARY_PATTERN = re.compile(r"\d+ passed|\d+ failed|\d+ error")


def _positive_integer(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the notation relationship test population in six-test, fresh-process batches."
        )
    )
    parser.add_argument(
        "-n",
        "--workers",
        dest="workers",
        type=_positive_integer,
        default=2,
        metavar="N",
        help="maximum batches running concurrently (default: 2)",
    )
    return parser.parse_args(argv)


def _collect_node_ids(repository_root: Path) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        str(_TEST_FILE),
    ]
    result = subprocess.run(
        command,
        cwd=repository_root,
        check=False,
        capture_output=True,
        text=True,
        timeout=_COLLECTION_TIMEOUT_SECONDS,
    )
    if result.returncode:
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        raise RuntimeError(f"pytest collection failed with exit code {result.returncode}")

    target_prefix = f"{_TEST_FILE}::"
    node_ids = [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip().startswith(target_prefix)
    ]
    if not node_ids:
        raise RuntimeError(f"pytest collected no tests from {_TEST_FILE}")
    return node_ids


def _split_batches(node_ids: list[str]) -> list[list[str]]:
    return [
        node_ids[index : index + _BATCH_SIZE] for index in range(0, len(node_ids), _BATCH_SIZE)
    ]


def _summary(output: str, return_code: int) -> str:
    for line in reversed(output.splitlines()):
        if _SUMMARY_PATTERN.search(line):
            return line.strip()
    return f"exit={return_code}"


def _run_batch(
    index: int,
    batch: list[str],
    repository_root: Path,
) -> tuple[int, int, str, str, str]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *batch],
        cwd=repository_root,
        check=False,
        capture_output=True,
        text=True,
        timeout=_BATCH_TIMEOUT_SECONDS,
    )
    return (
        index,
        result.returncode,
        _summary(result.stdout, result.returncode),
        result.stdout,
        result.stderr,
    )


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repository_root = Path(__file__).resolve().parents[1]
    try:
        batches = _split_batches(_collect_node_ids(repository_root))
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"Unable to prepare notation test batches: {exc}", file=sys.stderr)
        return 2

    concurrency = min(args.workers, len(batches))
    print(
        f"Running {sum(map(len, batches))} notation tests in {len(batches)} "
        f"batches of up to {_BATCH_SIZE}; max concurrency {concurrency}.",
        flush=True,
    )
    results = []
    try:
        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            futures = {
                executor.submit(_run_batch, index, batch, repository_root): index
                for index, batch in enumerate(batches, start=1)
            }
            for future in as_completed(futures):
                results.append(future.result())
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"Batch execution failed: {exc}", file=sys.stderr)
        return 2

    failures = 0
    for index, return_code, summary, stdout, stderr in sorted(results):
        print(f"batch {index:02d}/{len(batches):02d}: {summary}")
        if return_code:
            failures += 1
            if stdout:
                print(stdout, end="")
            if stderr:
                print(stderr, end="", file=sys.stderr)

    if failures:
        print(f"{failures} of {len(batches)} batches failed.", file=sys.stderr)
        return 1
    print(f"All {len(batches)} batches passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
