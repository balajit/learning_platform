# pipeline.py
import asyncio
import logging
from typing import Dict, List

from learning_platform.models.concept import ConceptCategory
from learning_platform.models.document import CanonicalDocument
from learning_platform.stages.concept_extractor.agents.extractor_review_agent import (
    ConceptReviewerAgent,
    OptimizedConceptReviewerAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
    ExtractedConcept,
)

_logger: logging.Logger = logging.getLogger(__name__)

def chunk_list(data: list, chunk_size: int):
    for i in range(0, len(data), chunk_size):
        yield data[i : i + chunk_size]


async def review_in_parallel(self, source_text: str, candidates: list[ConceptExtractionResult]):
    batches = list(chunk_list(candidates, chunk_size=4))

    # Fire all batch reviews concurrently
    tasks = [self.review_batch(source_text, batch) for batch in batches]

    results = await asyncio.gather(*tasks)

    # Flatten parallel batch results into a single clean list
    return [concept for batch in results for concept in batch]


class TwoPassConceptPipeline:
    def __init__(self, extractor_strategy, reviewer_agent: ConceptReviewerAgent):
        self.extractor = extractor_strategy
        self.reviewer = reviewer_agent

    async def run(self, doc, annotations=None, units=None) -> List[ConceptExtractionResult]:
        # Pass 1: Extraction (Generates Candidate Concepts)
        draft_concepts = await self.extractor.extract_async(doc, annotations or [], units or [])

        if not draft_concepts:
            return []

        # Extract combined plain text across nodes for reviewer context
        full_text = "\n\n".join(
            [
                node.content.text.to_plain_text()
                for node in doc.nodes
                if hasattr(node.content, "text")
            ]
        )

        # Pass 2: QA Audit / Review Pass
        final_concepts = await self.reviewer.review_concepts(
            source_text=full_text, candidate_concepts=draft_concepts
        )

        return final_concepts

    async def review_concepts_targeted(
        self, doc: CanonicalDocument, candidate_concepts: list[ConceptExtractionResult]
    ):
        # Build a quick lookup map of node_id -> node_text
        node_map = {
            str(node.id): node.content.text.to_plain_text()
            for node in doc.nodes
            if hasattr(node, "content")
        }

        # Attach only relevant text snippets to each candidate
        concepts_with_context = []
        for c in candidate_concepts:
            # Pull text ONLY for the nodes that generated this concept
            relevant_snippets = [node_map[nid] for nid in c.source_node_ids if nid in node_map]
            concepts_with_context.append(
                {"concept": c.model_dump(mode="json"), "context_snippets": relevant_snippets}
            )

        # Pass 2 now operates on tiny, highly-relevant text blocks instead of full documents
        return await self.client.review_with_snippets(concepts_with_context)


class FastTwoPassConceptPipeline:
    def __init__(
        self,
        extractor_strategy,
        reviewer_agent: OptimizedConceptReviewerAgent,
        batch_size: int = 4,
    ):
        self.extractor = extractor_strategy
        self.reviewer = reviewer_agent
        self.batch_size = batch_size

    def _should_bypass_review(self, concept: ExtractedConcept) -> bool:
        """
        CONDITIONAL SHORT-CIRCUITING:
        Bypasses Pass 2 if the candidate concept carries zero risk of circular description.
        """
        # Rule A: If already marked as 'application' with no description, it's safe.
        if concept.category == ConceptCategory.APPLICATION and concept.description is None:
            return True

        # Rule B: Concepts with no description and no source nodes can be passed through safely.
        if concept.description is None and not concept.source_node_ids:
            return True

        return False

    def _build_node_map(self, doc) -> dict[str, str]:
        """Extracts text for each node ID in the document for fast lookup."""
        node_map = {}
        for node in getattr(doc, "nodes", []):
            node_id = str(node.id)
            if hasattr(node, "content") and hasattr(node.content, "text"):
                node_map[node_id] = node.content.text.to_plain_text()
            elif hasattr(node, "text"):
                node_map[node_id] = str(node.text)
        return node_map

    async def run(self, doc, annotations=None, units=None) -> List[ExtractedConcept]:
        # ----------------------------------------------------
        # Pass 1: Extraction Strategy (Draft Concepts)
        # ----------------------------------------------------
        draft_concepts: List[ExtractedConcept] = await self.extractor.extract_async(
            doc, annotations or [], units or []
        )

        if not draft_concepts:
            return []

        # ----------------------------------------------------
        # Short-Circuit Evaluation
        # ----------------------------------------------------
        to_review: List[ExtractedConcept] = []
        bypassed_concepts: List[ExtractedConcept] = []

        for concept in draft_concepts:
            if self._should_bypass_review(concept):
                bypassed_concepts.append(concept)
            else:
                to_review.append(concept)

        # If everything bypassed, exit early without calling Pass 2
        if not to_review:
            return bypassed_concepts

        # ----------------------------------------------------
        # Pass 2: Targeted Snippet Context + Parallel Batches
        # ----------------------------------------------------
        node_map = self._build_node_map(doc)
        targeted_payloads = []

        for concept in to_review:
            # TARGETED CONTEXT: Pull text snippets ONLY for associated node IDs
            snippets = [node_map[nid] for nid in concept.source_node_ids if nid in node_map]

            targeted_payloads.append(
                {
                    "concept": concept.model_dump(mode="json"),
                    "snippets": snippets if snippets else ["No explicit node snippet found."],
                }
            )

        # Chunk into small parallel batches
        batches = [
            targeted_payloads[i : i + self.batch_size]
            for i in range(0, len(targeted_payloads), self.batch_size)
        ]

        # Execute concurrent calls across batches
        tasks = [self.reviewer.review_targeted_batch(batch) for batch in batches]
        batch_results = await asyncio.gather(*tasks)

        # Flatten reviewed concepts
        reviewed_concepts = [concept for sublist in batch_results for concept in sublist]

        # Merge reviewed concepts back with short-circuited concepts
        return reviewed_concepts + bypassed_concepts



import asyncio
import json
from typing import AsyncGenerator, List, Dict, Any
from pydantic import BaseModel, Field
from openai import AsyncOpenAI

# Rely on your existing models (ExtractedConcept, ExtractionPayload, etc.)


import asyncio
import json
from typing import AsyncGenerator
from learning_platform.models.document import CanonicalDocument
from learning_platform.stages.concept_extractor._helpers import plain_text
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
    ExtractedConcept,
)

class SSENodeReviewerPipeline:
    def __init__(
        self,
        extractor_strategy,
        reviewer_agent,
        batch_size: int = 3,
        batch_timeout_seconds: float = 12.0,
        max_concurrent_llm_calls: int = 2,
    ):
        self.extractor = extractor_strategy
        self.reviewer = reviewer_agent
        self.batch_size = batch_size
        self.batch_timeout = batch_timeout_seconds
        self.llm_semaphore = asyncio.Semaphore(max_concurrent_llm_calls)

    async def _bounded_review_batch(self, batch: list[dict[str, Any]]):
        """Wraps the reviewer agent call inside the semaphore context manager."""
        async with self.llm_semaphore:
            _logger.debug(f"[Semaphore] Entering LLM execution slot for batch size {len(batch)}...")
            result = await self.reviewer.review_targeted_batch(batch)
            _logger.debug("[Semaphore] Exiting LLM slot, releasing capacity.")
            return result

    def _prepare_node_payloads(self, doc: CanonicalDocument) -> tuple[list[dict[str, str]], dict[str, str]]:
        """Converts CanonicalDocument nodes into agent-compatible dicts and lookup maps."""
        text_nodes = []
        node_map = {}
        for node in doc.nodes:
            text = plain_text(node)
            if text and text.strip():
                nid = str(node.id)
                cleaned_text = text.strip()
                text_nodes.append({"id": nid, "text": cleaned_text})
                node_map[nid] = cleaned_text
        return text_nodes, node_map

    def _should_bypass_review(self, concept: ExtractedConcept) -> bool:
        if concept.description is None:
            return True
        return False

    async def run_pipeline(self, doc: CanonicalDocument) -> ConceptExtractionResult:
        """Executes full non-streaming pipeline execution pass."""
        text_nodes, node_map = self._prepare_node_payloads(doc)
        if not text_nodes:
            return ConceptExtractionResult(concepts=[])

        # Pass 1
        draft_result = await self.extractor.extract_concepts(text_nodes)
        if not draft_result or not draft_result.concepts:
            return ConceptExtractionResult(concepts=[])

        # Partition for Pass 2
        to_review, short_circuited = [], []
        for c in draft_result.concepts:
            (short_circuited if self._should_bypass_review(c) else to_review).append(c)

        if not to_review:
            return ConceptExtractionResult(concepts=short_circuited)

        # Pass 2 Batches
        targeted_payloads = [
            {
                "concept": c.model_dump(mode="json"),
                "snippets": [node_map[nid] for nid in c.source_node_ids if nid in node_map] or ["No explicit snippet found."],
            }
            for c in to_review
        ]

        batches = [
            targeted_payloads[i : i + self.batch_size]
            for i in range(0, len(targeted_payloads), self.batch_size)
        ]

        tasks = [self.reviewer.review_targeted_batch(b) for b in batches]
        batch_results = await asyncio.gather(*tasks)

        audited_concepts = [c for res in batch_results for c in res.concepts]
        return ConceptExtractionResult(concepts=short_circuited + audited_concepts)

    async def run_sse(self, doc: CanonicalDocument) -> AsyncGenerator[str, None]:
        """Streams Pass 1 and Pass 2 lifecycle events via SSE."""
        yield f"event: status\ndata: {json.dumps({'message': 'Starting Pass 1 extraction...'})}\n\n"

        text_nodes, node_map = self._prepare_node_payloads(doc)
        if not text_nodes:
            yield f"event: status\ndata: {json.dumps({'message': 'No text nodes to process.'})}\n\n"
            return

        # Pass 1: Calls extractor with formatted text_nodes list
        draft_result: ConceptExtractionResult = await self.extractor.extract_concepts(text_nodes)

        if not draft_result or not draft_result.concepts:
            yield f"event: status\ndata: {json.dumps({'message': 'No concepts found.'})}\n\n"
            yield f"event: complete\ndata: {json.dumps({'message': 'Extraction finished.', 'total': 0})}\n\n"
            return

        yield f"event: pass_1_concepts\ndata: {draft_result.model_dump_json()}\n\n"

        # Partition concepts
        to_review, short_circuited = [], []
        for c in draft_result.concepts:
            (short_circuited if self._should_bypass_review(c) else to_review).append(c)

        if short_circuited:
            yield f"event: reviewed_concepts\ndata: {ConceptExtractionResult(concepts=short_circuited).model_dump_json()}\n\n"

        if not to_review:
            yield f"event: complete\ndata: {json.dumps({'message': 'Pipeline complete.', 'total': len(draft_result.concepts)})}\n\n"
            return

        # Build batches for Pass 2
        targeted_payloads = [
            {
                "concept": c.model_dump(mode="json"),
                "snippets": [node_map[nid] for nid in c.source_node_ids if nid in node_map] or ["No explicit snippet found."],
            }
            for c in to_review
        ]

        batches = [
            targeted_payloads[i : i + self.batch_size]
            for i in range(0, len(targeted_payloads), self.batch_size)
        ]

        tasks = [asyncio.create_task(self._bounded_review_batch(b)) for b in batches]
        pending = set(tasks)

        # Single stream consumption loop
        while pending:
            done, pending = await asyncio.wait(pending, timeout=5.0, return_when=asyncio.FIRST_COMPLETED)
            if not done:
                yield ": heartbeat / processing\n\n"
                continue

            for task in done:
                try:
                    audited_result: ConceptExtractionResult | None = await task
                except Exception as err:
                    _logger.error(f"[SSE Loop] Task raised an unexpected error: {err}")
                    audited_result = None

                # Fallback guard to prevent NoneType attribute errors
                if audited_result is None:
                    _logger.warning(
                        "[SSE Loop] Pass 2 batch returned None; yielding empty or recovered concept payload."
                    )
                    audited_result = ConceptExtractionResult(concepts=[])

                yield f"event: reviewed_concepts\ndata: {audited_result.model_dump_json()}\n\n"

        yield f"event: complete\ndata: {json.dumps({'message': 'Pipeline complete.', 'total': len(draft_result.concepts)})}\n\n"

    async def run_pipeline_nodes(
        self, text_nodes: list[dict[str, str]], node_map: dict[str, str]
    ) -> ConceptExtractionResult:
        """Executes Pass 1 and Pass 2 audit over structured text nodes without streaming."""
        if not text_nodes:
            return ConceptExtractionResult(concepts=[])

        # Pass 1: Extraction
        draft_result: ConceptExtractionResult = await self.extractor.extract_concepts(text_nodes)
        if not draft_result or not draft_result.concepts:
            return ConceptExtractionResult(concepts=[])

        # Partition: Short-circuit safe concepts vs candidates for Pass 2 review
        to_review: list[ExtractedConcept] = []
        short_circuited: list[ExtractedConcept] = []

        for c in draft_result.concepts:
            if self._should_bypass_review(c):
                short_circuited.append(c)
            else:
                to_review.append(c)

        if not to_review:
            return ConceptExtractionResult(concepts=short_circuited)

        # Build targeted snippets context for Pass 2
        targeted_payloads = [
            {
                "concept": c.model_dump(mode="json"),
                "snippets": [node_map[nid] for nid in c.source_node_ids if nid in node_map]
                or ["No explicit node snippet found."],
            }
            for c in to_review
        ]

        # Batch execution
        batches = [
            targeted_payloads[i : i + self.batch_size]
            for i in range(0, len(targeted_payloads), self.batch_size)
        ]

        tasks = [self.reviewer.review_targeted_batch(batch) for batch in batches]
        batch_results = await asyncio.gather(*tasks)

        audited_concepts = [concept for res in batch_results for concept in res.concepts]

        return ConceptExtractionResult(concepts=short_circuited + audited_concepts)