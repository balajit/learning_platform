"""Repository for managing asynchronous background jobs, batches, items, and LLM metadata extensions."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.jobs import (
    JobBatchRow,
    JobItemErrorRow,
    JobItemRow,
    JobRow,
    LLMJobRow,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)


class JobRepository:
    """Manages CRUD, execution tracking metrics, and retry state across generalized background jobs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session

    async def find_job_by_id(self, job_id: UUID) -> JobRow | None:
        """Fetches a parent job header by its unique ID."""
        stmt = select(JobRow).where(JobRow.id == job_id)
        return (await self._session.execute(stmt)).scalars().first()

    async def create_job(
        self,
        job_type: str,
        items_data: list[dict],
        document_id: UUID | None = None,
        study_plan_id: UUID | None = None,
        provider: str | None = None,
        model_name: str | None = None,
        system_prompt: str | None = None,
        json_schema: str | None = None,
        batches_data: list[dict] | None = None,
        max_retries: int = 3,
        metadata: dict | None = None,
    ) -> JobRow:
        """Creates an overall job, its items, optional batch definitions, and optional LLM sidecar metadata in a single transaction."""
        job = JobRow(
            document_id=document_id,
            study_plan_id=study_plan_id,
            job_type=job_type,
            status="pending",
            max_retries=max_retries,
            total_items=len(items_data),
            succeeded_items=0,
            failed_items=0,
            metadata_payload=json.dumps(metadata) if metadata else None,
        )
        self._session.add(job)
        await self._session.flush()  # Populates job.id

        # 1. Attach LLM-specific parameters to 1:1 extension table if provided
        if provider and model_name:
            llm_details = LLMJobRow(
                job_id=job.id,
                provider=provider,
                model_name=model_name,
                system_prompt=system_prompt,
                json_schema=json_schema,
            )
            self._session.add(llm_details)

        # 2. Map and create optional JobBatch rows
        batch_id_map: dict[int, UUID] = {}
        if batches_data:
            for b_idx, b_data in enumerate(batches_data):
                batch_row = JobBatchRow(
                    job_id=job.id,
                    batch_index=b_data.get("batch_index", b_idx),
                    external_batch_id=b_data.get("external_batch_id"),
                    provider=provider or b_data.get("provider"),
                    status=b_data.get("status", "pending"),
                    item_count=b_data.get("item_count", 0),
                )
                self._session.add(batch_row)
                await self._session.flush()
                batch_id_map[b_idx] = batch_row.id

        # 3. Create JobItems linked to primary job and optional batch
        for idx, item in enumerate(items_data):
            item_batch_index = item.get("batch_index")
            linked_batch_id = (
                batch_id_map.get(item_batch_index)
                if item_batch_index is not None
                else None
            )

            job_item = JobItemRow(
                job_id=job.id,
                batch_id=linked_batch_id,
                node_id=str(item.get("node_id", f"item-{idx}")),
                custom_id=f"job-{job.id}-item-{idx}",
                item_order=idx,
                input_payload=json.dumps(item["payload"])
                if isinstance(item.get("payload"), dict)
                else str(item.get("payload", "")),
                status="pending",
                attempt_count=0,
            )
            self._session.add(job_item)

        await self._session.flush()
        _LOG.info(
            "Created Job %s (type=%s) with %d items and %d batches.",
            job.id,
            job_type,
            len(items_data),
            len(batch_id_map),
        )
        return job

    async def register_provider_batch(
        self,
        job_id: UUID,
        external_batch_id: str,
        provider: str,
        item_count: int,
        batch_index: int = 0,
    ) -> JobBatchRow:
        """Registers external batch execution tracking (e.g., commercial API batch jobs)."""
        batch = JobBatchRow(
            job_id=job_id,
            batch_index=batch_index,
            external_batch_id=external_batch_id,
            provider=provider,
            status="submitted",
            item_count=item_count,
        )
        self._session.add(batch)

        job = await self.find_job_by_id(job_id)
        if job:
            job.status = "in_progress"
            job.started_at = datetime.now(timezone.utc).replace(tzinfo=None)

        await self._session.flush()
        return batch

    async def record_item_success(
        self, item_id: UUID, raw_response: dict | str
    ) -> JobItemRow | None:
        """Marks a job item as succeeded and updates parent execution metrics."""
        stmt = select(JobItemRow).where(JobItemRow.id == item_id)
        item = (await self._session.execute(stmt)).scalars().first()

        if item is None:
            return None

        item.status = "succeeded"
        item.raw_response = (
            json.dumps(raw_response)
            if isinstance(raw_response, dict)
            else str(raw_response)
        )
        item.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

        await self._recalculate_job_metrics(item.job_id)
        await self._session.flush()
        return item

    async def record_item_failure(
        self, item_id: UUID, error_message: str, error_code: str | None = None
    ) -> JobItemRow | None:
        """Logs an item execution failure and appends to the error log table."""
        stmt = select(JobItemRow).where(JobItemRow.id == item_id)
        item = (await self._session.execute(stmt)).scalars().first()

        if item is None:
            return None

        item.attempt_count += 1
        item.status = "failed"
        item.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

        err_log = JobItemErrorRow(
            job_item_id=item.id,
            attempt_number=item.attempt_count,
            error_code=error_code,
            error_message=error_message,
        )
        self._session.add(err_log)

        await self._recalculate_job_metrics(item.job_id)
        await self._session.flush()
        return item

    async def get_failed_items_for_retry(self, job_id: UUID) -> list[JobItemRow]:
        """Fetches failed items eligible for retry based on the job's max_retries limit."""
        job = await self.find_job_by_id(job_id)
        if job is None:
            return []

        stmt = select(JobItemRow).where(
            JobItemRow.job_id == job_id,
            JobItemRow.status == "failed",
            JobItemRow.attempt_count < job.max_retries,
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def _recalculate_job_metrics(self, job_id: UUID) -> None:
        """Recalculates job counts and status based on child item progression."""
        job = await self.find_job_by_id(job_id)
        if job is None:
            return

        stmt = select(JobItemRow).where(JobItemRow.job_id == job_id)
        items = list((await self._session.execute(stmt)).scalars().all())

        succeeded = sum(1 for i in items if i.status == "succeeded")
        failed = sum(1 for i in items if i.status == "failed")

        job.succeeded_items = succeeded
        job.failed_items = failed

        if succeeded + failed == len(items):
            job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            if failed == 0:
                job.status = "completed"
            elif succeeded > 0:
                job.status = "partial_success"
            else:
                job.status = "failed"