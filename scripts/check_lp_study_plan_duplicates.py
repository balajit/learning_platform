"""Report duplicate current Study Plans without modifying database data.

The command is a migration preflight. It exits successfully when no document
has more than one plan, exits with status 1 when duplicates are found, and
exits with status 2 when no database URL is configured. It never deletes or
updates rows.
"""

from __future__ import annotations

import argparse
import asyncio
import os

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine

from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow


async def find_duplicates(database_url: str) -> list[tuple[object, int]]:
    engine = create_async_engine(database_url, pool_pre_ping=True)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                select(StudyPlanRow.document_id, func.count(StudyPlanRow.id))
                .group_by(StudyPlanRow.document_id)
                .having(func.count(StudyPlanRow.id) > 1)
            )
            return [(row[0], int(row[1])) for row in result.all()]
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", ""))
    args = parser.parse_args()
    if not args.database_url:
        print("DATABASE_URL is not configured; duplicate preflight was not run")
        return 2

    duplicates = asyncio.run(find_duplicates(args.database_url))
    if duplicates:
        print(f"duplicate_documents={len(duplicates)}")
        for document_id, count in duplicates:
            print(f"document_id={document_id} plan_count={count}")
        return 1
    print("duplicate_documents=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
