import json
import logging
from enum import Enum, StrEnum

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class JobStatus(StrEnum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    PARTIAL_FAILURE = "partial_failure"
    FAILED = "failed"


class ConceptPostProcessor:
    def __init__(self, db_session, batch_client, max_retries: int = 3):
        self.db = db_session
        self.batch_client = batch_client
        self.max_retries = max_retries

    async def process_document_background(self, document_id: str, node_batches: list):
        # 1. Create Job Tracker
        job = await self.db.create_job_record(
            document_id=document_id, status=JobStatus.PENDING, max_retries=self.max_retries
        )

        try:
            # 2. Submit to Anthropic / OpenAI Batch
            batch_id = await self.batch_client.submit_batch_job(node_batches, system_prompt="...")
            await self.db.update_job(job.id, batch_job_id=batch_id, status=JobStatus.SUBMITTED)

            # 3. Poll and gather results
            raw_results = await self.batch_client.poll_and_collect_results(batch_id)

            # 4. Parse & Persist Successes / Identify Failures
            failed_batches = []
            for item in raw_results:
                if item["status"] == "success":
                    concepts = self.parse_json_concepts(item["content"])
                    await self.db.persist_concepts_and_flashcards(document_id, concepts)
                else:
                    failed_batches.append(item)

            # 5. Handle Partial Failures with Retry Queue
            if failed_batches:
                await self.handle_failures(job, failed_batches)
            else:
                await self.db.update_job(job.id, status=JobStatus.COMPLETED)

        except Exception as exc:
            logger.error(f"Job processing fatal error: {exc}")
            await self.handle_job_retry(job)

    async def handle_failures(self, job, failed_items: list):
        """Attempts to re-run only the failed chunks up to max_retries."""
        if job.retry_count < job.max_retries:
            logger.warning(
                f"Retrying {len(failed_items)} failed nodes for job {job.id}. Attempt {job.retry_count + 1}"
            )

            await self.db.update_job(
                job.id,
                status=JobStatus.PARTIAL_FAILURE,
                retry_count=job.retry_count + 1,
                failed_nodes=[item["custom_id"] for item in failed_items],
            )

            # Extract failed node data and re-submit as a smaller batch
            retry_batches = [item["node_data"] for item in failed_items if "node_data" in item]
            await self.process_document_background(job.document_id, retry_batches)
        else:
            logger.error(f"Job {job.id} exceeded max retries. Marking FAILED in database.")
            await self.db.update_job(job.id, status=JobStatus.FAILED)
