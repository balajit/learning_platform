"""Concept Extractor — orchestrates strategies to build a ConceptMap.

The extractor runs every registered ``ConceptExtractionStrategy``,
merges the raw concept lists, deduplicates by name, scores importance,
and discovers relationships between concepts.

Design Principles
-----------------
- **Strategy pattern**: New extraction backends (LLM, knowledge base
  lookups, etc.) are added by registering a new strategy — zero
  changes to the orchestrator.
- **No content duplication**: Concepts carry ``source_node_ids`` and
  ``source_unit_ids`` that point back to the canonical document.
- **Composable**: The orchestrator is a plain class, not a singleton.
  Callers inject strategies via the constructor.
- **Page-aware**: ``extract_pages`` processes each page's text and
  annotations together, enabling page-level concept grouping.
"""

from __future__ import annotations

import logging
import math
import re
import time
from collections.abc import Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from learning_platform.models.annotation import Annotation
from learning_platform.models.concept import (
    Concept,
    ConceptMap,
    ConceptRelationship,
    RelationType,
)
from learning_platform.models.document import CanonicalDocument
from learning_platform.models.learning_unit import LearningUnit
from learning_platform.stages.concept_extractor.strategy import ConceptExtractionStrategy

if TYPE_CHECKING:
    from learning_platform.config import Settings
    from learning_platform.models.page_context import PageContext

_LOG = logging.getLogger(__name__)


class ConceptExtractor:
    """Orchestrates concept extraction from multiple strategies.

    Parameters
    ----------
    strategies : Sequence[ConceptExtractionStrategy] | None
        Ordered list of strategies to execute.  When ``None`` the
        extractor starts empty and strategies must be added via
        ``add_strategy()``.
    fail_fast : bool
        When ``True``, strategy exceptions raise immediately. When
        ``False``, failures are logged and processing continues.
    """

    def __init__(
        self,
        strategies: Sequence[ConceptExtractionStrategy] | None = None,
        *,
        fail_fast: bool = False,
    ) -> None:
        self._strategies: list[ConceptExtractionStrategy] = (
            list(strategies) if strategies is not None else []
        )
        self._fail_fast = fail_fast

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        strategies: Sequence[ConceptExtractionStrategy] | None = None,
    ) -> ConceptExtractor:
        """Build extractor with environment-aware failure policy and settings-configured strategies.

        Policy A:
        - debug=False => fail-fast
        - debug=True  => best-effort
        """
        if strategies is None:
            configured_strategies: list[ConceptExtractionStrategy] = []

            # 1. Base annotation-driven extraction
            if getattr(settings, "enable_annotation_strategy", True):
                from learning_platform.stages.concept_extractor.annotation_strategy import (
                    AnnotationStrategy,
                )

                configured_strategies.append(AnnotationStrategy())

            # 2. Rule-based extraction
            if getattr(settings, "enable_rule_based_strategy", True):
                from learning_platform.stages.concept_extractor.text_strategy import (
                    RuleBasedConceptExtractor,
                )

                configured_strategies.append(RuleBasedConceptExtractor())

            # 3. NLP spaCy extraction
            if getattr(settings, "enable_spacy_strategy", True):
                from learning_platform.stages.concept_extractor.spacy_strategy import (
                    SpacyConceptStrategy,
                )

                spacy_model = getattr(settings, "spacy_model_name", "en_core_web_sm")
                configured_strategies.append(SpacyConceptStrategy(model_name=spacy_model))

            # 4. Optional LLM strategy
            if getattr(settings, "enable_llm_strategy", False):
                from learning_platform.stages.concept_extractor.llm_strategy import (
                    LlmConceptStrategy,
                )

                configured_strategies.append(LlmConceptStrategy())

            strategies = configured_strategies

        return cls(strategies=strategies, fail_fast=not settings.debug)

    @property
    def strategies(self) -> list[ConceptExtractionStrategy]:
        """Return a copy of the current strategy list."""
        return list(self._strategies)

    def add_strategy(self, strategy: ConceptExtractionStrategy) -> None:
        """Register a strategy for future ``extract()`` calls."""
        self._strategies.append(strategy)

    @property
    def fail_fast(self) -> bool:
        """Return whether strategy errors fail the stage."""
        return self._fail_fast

    def extract(
        self,
        document: CanonicalDocument,
        annotations: list[Annotation],
        units: list[LearningUnit],
    ) -> ConceptMap:
        """Run all strategies and produce a deduplicated ``ConceptMap``.

        Steps
        -----
        1. Collect raw concepts from every strategy.
        2. Deduplicate by canonical name (case-insensitive).
        3. Aggregate mention counts and source references.
        4. Compute final importance scores.
        5. Discover relationships between concepts.
        6. Map concepts to their source learning units.
        """
        _LOG.info(
            "Extracting concepts from '%s' with %d strategies",
            document.title,
            len(self._strategies),
        )

        raw_concepts: list[Concept] = []
        for strategy in self._strategies:
            name = type(strategy).__name__
            _LOG.debug("Running strategy: %s", name)
            started = time.monotonic()
            try:
                found = strategy.extract(document, annotations, units)
                elapsed = time.monotonic() - started
                _LOG.debug("  → %d concepts from %s in %.3fs", len(found), name, elapsed)
                raw_concepts.extend(found)
            except Exception as exc:
                if self._fail_fast:
                    raise RuntimeError(f"Strategy {name} failed") from exc
                _LOG.exception("Strategy %s failed", name)

        merged = self._deduplicate(raw_concepts)
        self._score_importance(merged, document)
        relationships = self._detect_relationships(merged, document)
        relationships.extend(self._detect_prerequisites(merged, document))
        self._map_to_units(merged, units)
        orphaned = [c for c in merged if not c.source_unit_ids]
        if orphaned:
            _LOG.warning(
                "Concepts without unit linkage (unreachable in graph/practice): %d, e.g. %s",
                len(orphaned),
                [c.name for c in orphaned[:5]],
            )

        _LOG.info(
            "Concept extraction complete: %d raw → %d merged, %d relationships",
            len(raw_concepts),
            len(merged),
            len(relationships),
        )
        if _LOG.isEnabledFor(logging.DEBUG):
            from collections import Counter

            _LOG.debug(
                "Concept breakdown: %s",
                dict(Counter(c.category.value for c in merged).most_common()),
            )

        return ConceptMap(concepts=merged, relationships=relationships)

    def extract_pages(
        self,
        pages: list[PageContext],
        units: list[LearningUnit],
    ) -> ConceptMap:
        """Extract concepts from page-grouped nodes.

        For each page, creates a temporary ``CanonicalDocument`` with
        that page's nodes and runs strategies against it.  The page's
        annotations and pre-built units are passed to strategies.

        After per-page extraction, concepts are deduplicated, scored,
        and relationships are detected across all pages.
        """
        from learning_platform.models.document import (
            DocumentMetadata,
        )

        _LOG.info(
            "Extracting concepts from %d pages with %d strategies",
            len(pages),
            len(self._strategies),
        )

        raw_concepts: list[Concept] = []

        for page in pages:
            if not page.nodes:
                continue

            page_doc = CanonicalDocument(
                source=f"page_{page.page_number}",
                title=page.heading or f"Page {page.page_number}",
                metadata=DocumentMetadata(
                    title=page.heading or f"Page {page.page_number}",
                ),
                nodes=page.nodes,
            )

            # Find units that overlap with this page's nodes
            page_node_ids = {n.id for n in page.nodes}
            page_units = [
                u for u in units if any(nid in page_node_ids for nid in u.source_node_ids)
            ]

            for strategy in self._strategies:
                name = type(strategy).__name__
                _LOG.debug("Running strategy on page %d: %s", page.page_number, name)
                try:
                    found = strategy.extract(page_doc, page.annotations, page_units)
                    _LOG.debug(
                        "  → %d concepts from %s on page %d",
                        len(found),
                        name,
                        page.page_number,
                    )
                    raw_concepts.extend(found)
                except Exception as exc:
                    if self._fail_fast:
                        raise RuntimeError(
                            f"Strategy {name} failed on page {page.page_number}"
                        ) from exc
                    _LOG.exception("Strategy %s failed on page %d", name, page.page_number)

        merged = self._deduplicate(raw_concepts)

        # Build a full document snapshot for relationship detection
        all_nodes = [n for p in pages for n in p.nodes]
        full_doc = CanonicalDocument(
            source="aggregated",
            title="Aggregated",
            metadata=DocumentMetadata(title="Aggregated"),
            nodes=all_nodes,
        )
        self._score_importance(merged, full_doc)
        relationships = self._detect_relationships(merged, full_doc)
        relationships.extend(self._detect_prerequisites(merged, full_doc))
        self._map_to_units(merged, units)
        orphaned = [c for c in merged if not c.source_unit_ids]
        if orphaned:
            _LOG.warning(
                "Concepts without unit linkage (unreachable in graph/practice): %d, e.g. %s",
                len(orphaned),
                [c.name for c in orphaned[:5]],
            )

        _LOG.info(
            "Page-aware concept extraction complete: %d raw → %d merged, %d relationships",
            len(raw_concepts),
            len(merged),
            len(relationships),
        )

        return ConceptMap(concepts=merged, relationships=relationships)

    # ──────────────────────────────────────────────────────────────────────
    # Deduplication
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _deduplicate(concepts: list[Concept]) -> list[Concept]:
        """Merge concepts with the same canonical name *and category*.

        When two concepts share a name (case-insensitive) within the same
        category, the merged result keeps the higher importance, sums
        mention counts, and unions source references and aliases.
        Cross-category concepts (e.g. a SKILL and a VOCABULARY with the
        same surface form) are kept separate so category metadata survives.
        """
        best: dict[tuple[str, str], Concept] = {}

        for c in concepts:
            key = (c.name.lower(), str(c.category))
            existing = best.get(key)
            if existing is None:
                best[key] = c
            else:
                # Merge into existing
                existing.mention_count += c.mention_count
                existing.importance = max(existing.importance, c.importance)
                for nid in c.source_node_ids:
                    if nid not in existing.source_node_ids:
                        existing.source_node_ids.append(nid)
                for uid in c.source_unit_ids:
                    if uid not in existing.source_unit_ids:
                        existing.source_unit_ids.append(uid)
                for alias in c.aliases:
                    if alias not in existing.aliases:
                        existing.aliases.append(alias)

        return list(best.values())

    # ──────────────────────────────────────────────────────────────────────
    # Importance scoring
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _score_importance(
        concepts: list[Concept], document: CanonicalDocument | None = None
    ) -> None:
        """Recompute importance based on mention frequency.

        Mention counts are recounted from the document text (case-insensitive
        whole-word matches of the concept name and aliases) so importance
        reflects how often a concept actually appears — not just how many
        strategies happened to fire.  The recount never lowers a count the
        strategies already established.  Importance is normalised to
        ``[0.0, 1.0]`` using a log scale so very frequent terms don't dominate.
        """
        if not concepts:
            return

        if document is not None:
            from learning_platform.models.document import plain_text

            full_text = "\n".join(plain_text(n) for n in document.nodes)
            for c in concepts:
                count = 0
                for name in [c.name, *c.aliases]:
                    if name:
                        count += len(
                            re.findall(rf"\b{re.escape(name)}\b", full_text, re.IGNORECASE)
                        )
                c.mention_count = max(count, c.mention_count, len(c.source_node_ids))

        max_mentions = max(c.mention_count for c in concepts) or 1
        for c in concepts:
            # Logarithmic scaling:  log(1 + mentions) / log(1 + max)
            c.importance = round(
                math.log(1 + c.mention_count) / math.log(1 + max_mentions),
                3,
            )

    # ──────────────────────────────────────────────────────────────────────
    # Relationship detection
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _detect_relationships(
        concepts: list[Concept],
        document: CanonicalDocument,
    ) -> list[ConceptRelationship]:
        """Discover relationships between concepts.

        Rules:
        - DEFINITION concepts that appear in the same node as a
          VOCABULARY concept get a ``RELATES_TO`` edge.
        - Any two concepts sharing ≥ 2 source nodes get a
          ``RELATES_TO`` edge.
        """
        relationships: list[ConceptRelationship] = []
        seen_edges: set[tuple[str, str, str]] = set()

        node_index: dict[str, list[Concept]] = {}
        for c in concepts:
            for nid in c.source_node_ids:
                key = str(nid)
                node_index.setdefault(key, []).append(c)

        for _node_id, co_occurring in node_index.items():
            for i in range(len(co_occurring)):
                for j in range(i + 1, len(co_occurring)):
                    a = co_occurring[i]
                    b = co_occurring[j]

                    if a.id == b.id:
                        continue

                    # Ensure consistent ordering for dedup
                    src, tgt = (a.id, b.id) if str(a.id) < str(b.id) else (b.id, a.id)
                    edge_key = (str(src), str(tgt), RelationType.RELATES_TO)
                    if edge_key in seen_edges:
                        continue

                    # Enforce the documented rule: an edge needs ≥ 2 shared
                    # source nodes.  A single shared node is guaranteed for
                    # any two concepts in the same bucket, so without this
                    # guard every bucket becomes a complete RELATES_TO clique.
                    # NOTE: only record the edge key when an edge is actually
                    # created — otherwise a skipped co-occurrence pair would
                    # shadow the DEF↔VOCAB rule below (same pair, different
                    # key ordering) depending on UUID sort order.
                    shared = len(set(a.source_node_ids) & set(b.source_node_ids))
                    if shared < 2:
                        continue
                    seen_edges.add(edge_key)
                    weight = min(1.0, shared * 0.25)

                    relationships.append(
                        ConceptRelationship(
                            source_id=src,
                            target_id=tgt,
                            relation_type=RelationType.RELATES_TO,
                            weight=weight,
                        )
                    )

        # DEF ↔ VOCAB "relates_to" edges (two flavours):
        #  1. same canonical name in both categories (e.g. "force" defined
        #     as a DEFINITION and used as VOCABULARY) → weight 1.0;
        #  2. a DEFINITION that shares a source node with a VOCABULARY term
        #     contextualises it, even when the names differ → weight 0.8.
        # Flavour 2 preserves the pre-refactor behaviour where same-node
        # pairs linked regardless of name (category may be str or enum).
        def _category_of(concept: Concept) -> str:
            return str(getattr(concept.category, "value", concept.category)).lower()

        definitions = [c for c in concepts if _category_of(c) == "definition"]
        vocab = [c for c in concepts if _category_of(c) in ("vocab", "vocabulary")]
        for d in definitions:
            d_nodes = {str(n) for n in d.source_node_ids}
            for v in vocab:
                if d.id == v.id:
                    continue
                same_name = d.name.lower() == v.name.lower()
                shares_node = bool(d_nodes & {str(n) for n in v.source_node_ids})
                if not (same_name or shares_node):
                    continue
                # Use canonical (sorted) ordering for dedup so this rule
                # interoperates with the co-occurrence rule above; the
                # stored direction stays d → v (definition contextualises).
                s, t = (str(d.id), str(v.id)) if str(d.id) < str(v.id) else (str(v.id), str(d.id))
                edge_key = (s, t, RelationType.RELATES_TO)
                if edge_key in seen_edges:
                    continue
                seen_edges.add(edge_key)
                relationships.append(
                    ConceptRelationship(
                        source_id=d.id,
                        target_id=v.id,
                        relation_type=RelationType.RELATES_TO,
                        weight=1.0 if same_name else 0.8,
                    )
                )

        return relationships

    # ──────────────────────────────────────────────────────────────────────
    # Prerequisite mining
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _detect_prerequisites(
        concepts: list[Concept],
        document: CanonicalDocument,
    ) -> list[ConceptRelationship]:
        """Mine prerequisite edges from concept references in evidence text.

        If concept B is named (by name or alias, whole-word match) inside
        the evidence nodes of concept A, and B first appears earlier in
        reading order, then B is a prerequisite of A: edge ``B → A`` with
        type ``PREREQUISITE`` ("B first").  Pairs are considered once
        (canonical id ordering) and self-references are ignored.
        """
        import re

        node_text: dict[str, str] = {}
        node_order: dict[str, int] = {}
        for index, node in enumerate(document.nodes):
            key = str(node.id)
            if key not in node_order:
                node_order[key] = index
            try:
                from learning_platform.stages.concept_extractor._helpers import (
                    plain_text as _plain,
                )

                node_text[key] = _plain(node)
            except Exception:  # noqa: BLE001 — one bad node must not kill mining
                node_text[key] = ""

        def _names(concept: Concept) -> list[str]:
            seen: list[str] = []
            for term in [concept.name, *concept.aliases]:
                term = (term or "").strip()
                if term and term.lower() not in {t.lower() for t in seen}:
                    seen.append(term)
            return seen

        def _first_index(concept: Concept) -> int:
            positions = [node_order.get(str(nid), -1) for nid in concept.source_node_ids]
            positions = [p for p in positions if p >= 0]
            return min(positions) if positions else -1

        relationships: list[ConceptRelationship] = []
        seen_edges: set[tuple[str, str, str]] = set()
        lowered_text = {key: text.lower() for key, text in node_text.items()}

        for i, a in enumerate(concepts):
            for b in concepts[i + 1 :]:
                if a.id == b.id:
                    continue
                first_a = _first_index(a)
                first_b = _first_index(b)
                if first_a < 0 or first_b < 0 or first_a == first_b:
                    continue
                # Earlier concept is the prerequisite candidate; it must be
                # *named* in the later concept's evidence (not merely
                # co-occurring — that is RELATES_TO's job).
                earlier, later = (b, a) if first_b < first_a else (a, b)
                terms = _names(earlier)
                patterns = [(term, re.compile(rf"\b{re.escape(term.lower())}\b")) for term in terms]
                matched_nodes: list[UUID] = []
                matched_terms: set[str] = set()
                for source_node_id in later.source_node_ids:
                    evidence_text = lowered_text.get(str(source_node_id), "")
                    node_matches = [
                        term for term, pattern in patterns if pattern.search(evidence_text)
                    ]
                    if node_matches:
                        matched_nodes.append(source_node_id)
                        matched_terms.update(node_matches)
                if not matched_nodes:
                    continue
                edge_key = (str(earlier.id), str(later.id), RelationType.PREREQUISITE)
                if edge_key in seen_edges:
                    continue
                seen_edges.add(edge_key)
                relationships.append(
                    ConceptRelationship(
                        source_id=earlier.id,
                        target_id=later.id,
                        relation_type=RelationType.PREREQUISITE,
                        weight=0.6,
                        metadata={
                            "evidence_kind": "named_concept_in_dependent_source_nodes",
                            "evidence_source_node_ids": [
                                str(source_id) for source_id in sorted(matched_nodes, key=str)
                            ],
                            "matched_prerequisite_terms": sorted(
                                matched_terms, key=lambda value: value.casefold()
                            ),
                            "prerequisite_semantic_id": str(earlier.id),
                            "dependent_semantic_id": str(later.id),
                            "direction": "prerequisite_to_dependent",
                        },
                    )
                )
        return relationships

    # ──────────────────────────────────────────────────────────────────────
    # Unit mapping
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _map_to_units(
        concepts: list[Concept],
        units: list[LearningUnit],
    ) -> None:
        """Populate ``source_unit_ids`` for each concept.

        A concept belongs to a unit if any of its ``source_node_ids``
        appears in that unit's ``source_node_ids``.
        """
        unit_node_index: dict[str, str] = {}
        for unit in units:
            for nid in unit.source_node_ids:
                unit_node_index[str(nid)] = str(unit.id)

        for c in concepts:
            seen_units: set[str] = set()
            for nid in c.source_node_ids:
                uid = unit_node_index.get(str(nid))
                if uid and uid not in seen_units:
                    seen_units.add(uid)
                    from uuid import UUID

                    c.source_unit_ids.append(UUID(uid))
