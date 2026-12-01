from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING

import nest_asyncio

from learning_platform.models.annotation import Annotation
from learning_platform.models.concept import Concept
from learning_platform.models.document import CanonicalDocument
from learning_platform.stages.concept_extractor._helpers import plain_text
from learning_platform.stages.concept_extractor.agents.extractor_agent_factory import (
    ConceptPipelineFactory,
)
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptCategory as AgentCategory,
)
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
)
from learning_platform.stages.concept_extractor.strategy import ConceptExtractionStrategy
from learning_platform.stages.concept_extractor.two_pass_concept_pipeline import (
    SSENodeReviewerPipeline,
)

if TYPE_CHECKING:
    from learning_platform.models.learning_unit import LearningUnit


_LOG = logging.getLogger(__name__)


class LlmConceptStrategy(ConceptExtractionStrategy):
    """LLM-based concept extraction strategy wrapping a two-pass pipeline.

    Processes CanonicalDocument nodes page-by-page or globally using paired
    Extractor and Reviewer agents instantiated via ConceptPipelineFactory.
    """

    def __init__(
        self,
        profile_override: str | None = None,
        batch_size: int = 3,
        batch_timeout_seconds: float = 12.0,
    ) -> None:
        """Instantiates the paired agents and wraps them in the two-pass pipeline."""
        extractor_agent, reviewer_agent = ConceptPipelineFactory.create_pipeline_agents(
            profile_override
        )
        self.pipeline = SSENodeReviewerPipeline(
            extractor_strategy=extractor_agent,
            reviewer_agent=reviewer_agent,
            batch_size=batch_size,
            batch_timeout_seconds=batch_timeout_seconds,
        )

    def extract(
        self,
        document: CanonicalDocument,
        annotations: list[Annotation],
        units: list[LearningUnit],
    ) -> list[Concept]:
        """Synchronous entry point fulfilling the platform strategy contract."""
        del annotations, units
        return self._run_async(self.extract_async(document))

    async def extract_async(self, document: CanonicalDocument) -> list[Concept]:
        """Asynchronous execution processing pages through the two-pass pipeline."""
        # 1. Group nodes by page number
        nodes_by_page: dict[int, list[dict[str, str]]] = defaultdict(list)
        node_map: dict[str, str] = {}

        for node in document.nodes:
            text = plain_text(node)
            if text and text.strip():
                node_id_str = str(node.id)
                cleaned_text = text.strip()
                page_idx = getattr(node, "page_number", 1) or getattr(node, "page", 1) or 1

                nodes_by_page[page_idx].append(
                    {
                        "id": node_id_str,
                        "text": cleaned_text,
                    }
                )
                node_map[node_id_str] = cleaned_text

        if not nodes_by_page:
            return []

        # 2. Run two-pass extraction & review page by page
        all_concepts: list[Concept] = []

        for page_num, page_nodes in nodes_by_page.items():
            audited_result: ConceptExtractionResult = await self.pipeline.run_pipeline_nodes(
                text_nodes=page_nodes, node_map=node_map
            )

            for item in audited_result.concepts:
                # Drop hallucinated references: the LLM sometimes invents
                # node IDs that do not exist in this document.  Keeping them
                # would orphan the concept downstream (no unit mapping, no
                # graph references) with no trace of why.
                valid_ids = [nid for nid in item.source_node_ids if nid in node_map]
                dropped = len(item.source_node_ids) - len(valid_ids)
                if dropped:
                    _LOG.warning(
                        "Dropping %d hallucinated source_node_id(s) for concept %r",
                        dropped,
                        item.name,
                    )
                all_concepts.append(
                    Concept(
                        name=item.name,
                        category=item.category,
                        source_node_ids=valid_ids,
                        page_number=page_num,
                        description=item.description,
                        # Frequency evidence for the global log-normalized
                        # importance score.  Without this every LLM concept
                        # scores 0.0 (log(1+0)) regardless of evidence.
                        mention_count=len(valid_ids),
                    )
                )

        return all_concepts

    async def extract_stream(self, document: CanonicalDocument) -> AsyncGenerator[str, None]:
        """Delegates directly to the pipeline's SSE streaming engine for UI web drivers."""
        async for frame in self.pipeline.run_sse(document):
            yield frame

    def _run_async(self, coro):
        """Executes an async coroutine synchronously inside active or new loops."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            nest_asyncio.apply()
            return loop.run_until_complete(coro)

        return asyncio.run(coro)

    @staticmethod
    def _map_category(agent_category: AgentCategory):
        """Maps agent schema categories to domain ConceptCategory enums."""
        from learning_platform.models.concept import ConceptCategory as DomainCategory

        return DomainCategory(agent_category.value)
