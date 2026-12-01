"""Validate the static shape of the Learning Platform Alembic chain.

This check is intentionally database-free. It verifies revision identifiers,
parent references, and the single expected head without applying migrations.
Online current/upgrade smoke checks require a configured target database and
remain part of persistence-phase qualification.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Revision:
    revision: str
    down_revision: str | None
    path: Path


def load_revisions(directory: Path) -> list[Revision]:
    revisions: list[Revision] = []
    for path in sorted(directory.glob("lp*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        values: dict[str, str | None] = {}
        for node in tree.body:
            if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
                continue
            if node.target.id not in {"revision", "down_revision"}:
                continue
            if isinstance(node.value, ast.Constant) and (
                node.value.value is None or isinstance(node.value.value, str)
            ):
                values[node.target.id] = node.value.value
        if "revision" not in values or "down_revision" not in values:
            raise ValueError(f"Missing revision metadata in {path}")
        revisions.append(Revision(values["revision"], values["down_revision"], path))
    return revisions


def validate_chain(directory: Path, expected_head: str | None = None) -> str:
    revisions = load_revisions(directory)
    if not revisions:
        raise ValueError(f"No LP revisions found in {directory}")

    by_id: dict[str, Revision] = {}
    for revision in revisions:
        if revision.revision in by_id:
            raise ValueError(f"Duplicate revision {revision.revision}")
        by_id[revision.revision] = revision

    roots = [revision for revision in revisions if revision.down_revision is None]
    if len(roots) != 1:
        raise ValueError(f"Expected one LP root, found {len(roots)}")

    for revision in revisions:
        if revision.down_revision is not None and revision.down_revision not in by_id:
            raise ValueError(
                f"Revision {revision.revision} references missing parent "
                f"{revision.down_revision}"
            )

    parents = {revision.down_revision for revision in revisions if revision.down_revision}
    heads = sorted(set(by_id) - parents)
    if len(heads) != 1:
        raise ValueError(f"Expected one LP head, found {heads}")
    head = heads[0]
    if expected_head is not None and head != expected_head:
        raise ValueError(f"Expected LP head {expected_head}, found {head}")
    return head


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--directory",
        type=Path,
        default=Path("alembic.lp/versions"),
    )
    parser.add_argument("--expected-head", default="lp008")
    args = parser.parse_args()
    head = validate_chain(args.directory, args.expected_head)
    print(f"lp_migration_chain=valid head={head}")


if __name__ == "__main__":
    main()
