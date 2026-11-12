"""Flashcard Seed Generator — Phase 1 (Stateless, definition/equation-based).

Extracts ``FlashcardSeed`` objects from cached ``PipelineResult`` data.
Called by the main app's ``services/flashcards.py`` when a user requests
AI-generated flashcards for a unit or lesson.

Phase 1 sources (no LLM required):
  - Definition blocks from the document (term → definition)
  - Equation blocks from the document (label → latex)
  - ConceptMap entries with descriptions (concept → description,
    importance-ranked, capped)

Phase 2 (future):
  - CuratorAgent.aanalyze() key_terms + question extraction (LLM path)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class FlashcardSeed:
    """A minimal flashcard front/back pair ready for persistence."""

    front: str
    back: str
    source_type: str  # "definition" | "equation"
    source_node_id: str | None = None


def _seeds_from_pipeline_result(result: object) -> list[FlashcardSeed]:
    """Extract FlashcardSeed list from a PipelineResult.

    Iterates all nodes in the canonical document and produces one seed per:
      - Definition node  → front=term, back=definition
      - Equation node    → front=label (or "Equation"), back=latex

    Then adds concept-based seeds from the pipeline's ConceptMap, ranked
    by importance (capped), so VOCABULARY/SKILL/RULE/PROCESS concepts —
    which have no dedicated node types — also become flashcards:
      - VOCABULARY/DEFINITION with a description → front=name, back=description
      - FORMULA with a description → front=name, back=description
      - SKILL/RULE/PROCESS/CONCEPT with a description → front=name, back=description
    """
    seeds: list[FlashcardSeed] = []

    try:
        document = getattr(result, "document", None)
        if document is None:
            return seeds

        nodes = getattr(document, "nodes", [])
        for node in nodes:
            content = getattr(node, "content", None)
            if content is None:
                continue
            block_type = getattr(content, "type", None)
            node_id = str(getattr(node, "id", ""))

            if block_type == "definition":
                term: str = getattr(content, "term", "").strip()
                definition: str = getattr(content, "definition", "").strip()
                if term and definition:
                    seeds.append(
                        FlashcardSeed(
                            front=term,
                            back=definition,
                            source_type="definition",
                            source_node_id=node_id,
                        )
                    )

            elif block_type == "equation":
                latex: str = getattr(content, "latex", "").strip()
                label: str = getattr(content, "label", "").strip()
                if latex:
                    front = label if label else "Equation"
                    seeds.append(
                        FlashcardSeed(
                            front=front,
                            back=latex,
                            source_type="equation",
                            source_node_id=node_id,
                        )
                    )
        seeds.extend(_seeds_from_concept_map(getattr(result, "concepts", None)))
    except Exception as exc:
        logger.warning("FlashcardSeed extraction failed: %s", exc)

    return seeds


# Maximum concept-based seeds per document (importance-ranked).
_MAX_CONCEPT_SEEDS = 50


def _seeds_from_concept_map(concept_map: object | None) -> list[FlashcardSeed]:
    """Build flashcard seeds from extracted concepts with descriptions.

    Concepts without a description are skipped — never fabricate backs.
    Ranked by importance so the most central concepts surface first.
    """
    if concept_map is None:
        return []
    concepts = list(getattr(concept_map, "concepts", []) or [])
    concepts.sort(key=lambda c: getattr(c, "importance", 0.0) or 0.0, reverse=True)
    seeds: list[FlashcardSeed] = []
    for concept in concepts:
        description = (getattr(concept, "description", None) or "").strip()
        if not description:
            continue
        name = (getattr(concept, "name", "") or "").strip()
        if not name:
            continue
        seeds.append(
            FlashcardSeed(
                front=name,
                back=description,
                source_type=f"concept:{getattr(concept, 'category', 'concept')}",
                source_node_id=None,
            )
        )
        if len(seeds) >= _MAX_CONCEPT_SEEDS:
            break
    return seeds


async def generate_seeds_for_unit(unit_id: int) -> list[FlashcardSeed]:
    """Generate flashcard seeds for a main-app unit.

    Phase 1: resolves the unit → course → document(s) via the learning platform
    cache and extracts seeds from all associated documents.

    Returns an empty list if no cached pipeline results are available.
    """
    from learning_platform.service import get_service

    service = get_service()
    seeds: list[FlashcardSeed] = []

    for doc_id in service.list_processed():
        result = service.get_cached(doc_id)
        if result is None:
            continue
        seeds.extend(_seeds_from_pipeline_result(result))

    # Deduplicate by (front, back) to avoid identical cards from multiple docs
    seen: set[tuple[str, str]] = set()
    deduped: list[FlashcardSeed] = []
    for seed in seeds:
        key = (seed.front, seed.back)
        if key not in seen:
            seen.add(key)
            deduped.append(seed)

    return deduped


async def generate_seeds_for_lesson(lesson_id: int) -> list[FlashcardSeed]:
    """Generate flashcard seeds for a main-app lesson.

    .. deprecated::
        Lesson scoping is not implemented — this returns seeds from **all**
        processed documents, exactly like :func:`generate_seeds_for_unit`.
        Callers must filter to the lesson themselves until the Phase 2
        lesson-to-LP-unit mapping lands.  Fine-grained lesson-to-LP-unit
        mapping is a Phase 2 concern.
    """
    import warnings

    warnings.warn(
        "generate_seeds_for_lesson is unscoped: it returns seeds for all "
        "processed documents, not just the requested lesson. Filter by "
        "lesson on the caller side.",
        DeprecationWarning,
        stacklevel=2,
    )
    return await generate_seeds_for_unit(lesson_id)
