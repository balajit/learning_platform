"""Service for chunking CanonicalDocument instances and orchestrating LLM job creation."""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from learning_platform.infrastructure.persistence.models.canonical_document import (
        CanonicalDocument,
        DocumentNode,
    )
    from learning_platform.infrastructure.persistence.models.llm_jobs import LLMJobRow
    from learning_platform.infrastructure.persistence.repositories.llm_jobs import (
        LLMJobRepository,
    )

_LOG = logging.getLogger(__name__)


class LLMJobService:
    """Orchestrates document chunking and handles provider dispatch for LLM jobs."""

    def __init__(
        self,
        job_repo: LLMJobRepository,
        batch_client_factory: Any = None,
    ) -> None:
        self._job_repo: LLMJobRepository = job_repo
        self._batch_client_factory: Any = batch_client_factory

    async def create_job_from_document(
        self,
        canonical_doc: CanonicalDocument,
        job_type: str,
        provider: str,
        model_name: str,
        pages_per_item: int = 5,
        max_items_per_batch: int = 50,
        study_plan_id: UUID | None = None,
        max_retries: int = 3,
        metadata: dict[str, Any] | None = None,
    ) -> LLMJobRow:
        """Slices document pages into items, constructs optional batch metadata,

        and delegates atomic DB creation to the repository.
        """
        # 1. Slice CanonicalDocument pages into item payloads
        raw_items = self._slice_pages_to_items(
            canonical_doc=canonical_doc,
            pages_per_item=pages_per_item,
        )

        supports_native = self._supports_native_batching(provider)

        batches_data: list[dict[str, Any]] | None = None

        if supports_native and raw_items:
            # 2. Group items into batch metadata definitions if provider supports batching
            batches_data = []
            item_chunks = [
                raw_items[i : i + max_items_per_batch]
                for i in range(0, len(raw_items), max_items_per_batch)
            ]

            for batch_index, chunk in enumerate(item_chunks):
                # Tag each item with its target batch index
                for item in chunk:
                    item["batch_index"] = batch_index

                batches_data.append(
                    {
                        "batch_index": batch_index,
                        "item_count": len(chunk),
                        "status": "pending",
                        "external_batch_id": None,
                    }
                )

        # 3. Enrich metadata
        job_metadata = metadata or {}
        job_metadata.update(
            {
                "pages_per_item": pages_per_item,
                "document_title": canonical_doc.title,
                "supports_native_batching": supports_native,
            }
        )

        # 4. Delegate job, batch, and item creation atomically to repository
        job_row = await self._job_repo.create_job(
            document_id=canonical_doc.id,
            job_type=job_type,
            provider=provider,
            model_name=model_name,
            items_data=raw_items,
            batches_data=batches_data,
            study_plan_id=study_plan_id,
            max_retries=max_retries,
            metadata=job_metadata,
        )

        _LOG.info(
            "Created job %s with %d item(s) and %d batch(es).",
            job_row.id,
            len(raw_items),
            len(batches_data) if batches_data else 0,
        )

        return job_row

    def _slice_pages_to_items(
        self, canonical_doc: CanonicalDocument, pages_per_item: int
    ) -> list[dict[str, Any]]:
        """Groups document nodes into page windows and formats item payloads."""
        if pages_per_item <= 0:
            raise ValueError(f"pages_per_item must be > 0, got {pages_per_item}")

        page_node_map: dict[int, list[DocumentNode]] = defaultdict(list)
        for node in canonical_doc.nodes:
            page_node_map[node.page].append(node)

        sorted_pages = sorted(page_node_map.keys())
        if not sorted_pages:
            return []

        items_data: list[dict[str, Any]] = []
        for i in range(0, len(sorted_pages), pages_per_item):
            batch_pages = sorted_pages[i : i + pages_per_item]
            start_page, end_page = batch_pages[0], batch_pages[-1]

            chunk_nodes: list[DocumentNode] = []
            for page in batch_pages:
                chunk_nodes.extend(page_node_map[page])

            payload = {
                "document_id": str(canonical_doc.id),
                "start_page": start_page,
                "end_page": end_page,
                "pages": batch_pages,
                "node_count": len(chunk_nodes),
                "nodes": [
                    {
                        "id": str(node.id),
                        "page": node.page,
                        "type": str(node.content.type),
                        "text": getattr(node.content, "text", None)
                        and getattr(node.content.text, "plain_text", None)
                        or str(node.content),
                    }
                    for node in chunk_nodes
                ],
            }

            items_data.append(
                {
                    "node_id": f"pages-{start_page}-to-{end_page}",
                    "payload": payload,
                }
            )

        return items_data

    def _supports_native_batching(self, provider: str) -> bool:
        """Determines if the provider natively supports asynchronous Batch APIs."""
        supported_providers = {"anthropic_batch", "openai_batch"}
        return provider.lower() in supported_providers
