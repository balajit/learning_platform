"""Step-0 calibration: bank the pipeline baseline scorecard.

Reads stored page rows for a completed process and runs the
harness against native ground truth. Usage:

    .venv/bin/python -m learning_platform.verification.baseline \\
        /path/to/doc.pdf <process-uuid> <out-dir> [--pipeline pipeline]
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID


async def _fetch_pages(process_id: str) -> dict[int, list[dict]]:
    import sys as _sys

    _sys.path.insert(0, "src")
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    url = (
        "postgresql+asyncpg://postgres_user:secure_password_here"
        "@localhost:5433/learning_platform_testing"
    )
    eng = create_async_engine(url, poolclass=NullPool, connect_args={"timeout": 30})
    try:
        async with eng.connect() as c:
            r = await c.execute(
                text(
                    "SELECT page_no, nodes_json FROM lp_document_pages "
                    "WHERE process_id=:p ORDER BY page_no"
                ),
                {"p": UUID(process_id)},
            )
            return {row[0]: (row[1] or []) for row in r.all()}
    finally:
        await eng.dispose()


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    abs_path, process_id, out_dir = argv[1], argv[2], argv[3]
    pipeline = argv[4] if len(argv) > 4 else "pipeline"
    from learning_platform.verification.harness import run_document

    pages = asyncio.run(_fetch_pages(process_id))
    print(f"pages: {len(pages)}")
    whole = run_document(abs_path, pages, pipeline, out_dir)
    Path(out_dir, "baseline.json").write_text(json.dumps(whole, indent=2))
    print(
        f"verdict: {whole['verdict']} ({whole['pages_passed']}/{whole['pages_total']} pages pass)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
