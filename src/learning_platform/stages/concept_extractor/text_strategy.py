from __future__ import annotations

import re
from typing import TYPE_CHECKING

from learning_platform.models.annotation import (
    Annotation,
    DefinitionAnnotation,
    EquationAssociationAnnotation,
    KeyTermAnnotation,
    ObjectiveAnnotation,
)
from learning_platform.models.concept import Concept, ConceptCategory
from learning_platform.models.document import CanonicalDocument, Definition, Equation, plain_text
from learning_platform.stages.concept_extractor.strategy import ConceptExtractionStrategy

if TYPE_CHECKING:
    from learning_platform.models.learning_unit import LearningUnit

# Pre-compile regexes at module level to prevent runtime recompilation overhead
RULE_PATTERN = re.compile(r"\b(?:Rule|Theorem|Law|Axiom)\s*\d*[:\-–—]?\s*([A-Z][^\n.]+)", re.I)
PROC_PATTERN = re.compile(
    r"\b(?:Step\s*\d+|Algorithm|Procedure)\s*[:\-–—]?\s*([A-Z][^\n.]+)", re.I
)


class RuleBasedConceptExtractor(ConceptExtractionStrategy):
    """Rule-based strategy for identifying concepts from text structure and annotations.

    Strictly extracts un-scored, un-linked raw Concept models and delegates
    deduplication, scoring, and relationship generation to ConceptExtractor.
    """

    def extract(
        self,
        document: CanonicalDocument,
        loc_annotations: list[Annotation],
        units: list[LearningUnit],
    ) -> list[Concept]:
        """Extract raw domain concepts from document nodes, annotations, and text patterns."""
        concepts: list[Concept] = []

        # 1. Process Structural Document Nodes (FORMULA & DEFINITION)
        for node in document.nodes:
            content = node.content

            if isinstance(content, Equation):
                label = content.label.strip() or f"Equation (Page {node.page})"
                concepts.append(
                    Concept(
                        name=label,
                        category=ConceptCategory.FORMULA,
                        source_node_ids=[node.id],
                        mention_count=1,
                    )
                )

            elif isinstance(content, Definition):
                term = content.term.strip()
                if term:
                    concepts.append(
                        Concept(
                            name=term,
                            category=ConceptCategory.DEFINITION,
                            source_node_ids=[node.id],
                            mention_count=1,
                        )
                    )

        # 2. Process Detector Annotations
        for ann in loc_annotations:
            if isinstance(ann, DefinitionAnnotation) and ann.term:
                concepts.append(
                    Concept(
                        name=ann.term.strip(),
                        category=ConceptCategory.DEFINITION,
                        importance=ann.confidence,
                        source_node_ids=[ann.node_id],
                        mention_count=1,
                    )
                )

            elif isinstance(ann, KeyTermAnnotation) and ann.term:
                concepts.append(
                    Concept(
                        name=ann.term.strip(),
                        category=ConceptCategory.VOCABULARY,
                        importance=ann.confidence,
                        source_node_ids=[ann.node_id],
                        mention_count=1,
                    )
                )

            elif isinstance(ann, ObjectiveAnnotation) and ann.objective_text:
                concepts.append(
                    Concept(
                        name=ann.objective_text.strip()[:120],
                        category=ConceptCategory.SKILL,
                        importance=ann.confidence * 0.8,
                        source_node_ids=[ann.node_id],
                        mention_count=1,
                    )
                )

            elif isinstance(ann, EquationAssociationAnnotation) and ann.label:
                concepts.append(
                    Concept(
                        name=ann.label.strip(),
                        category=ConceptCategory.FORMULA,
                        source_node_ids=[ann.node_id],
                        mention_count=1,
                    )
                )

        # 3. Rule/Regex Matching over Document Plain Text (RULE, PROCESS)
        for node in document.nodes:
            text = plain_text(node)
            if not text:
                continue

            for match in RULE_PATTERN.finditer(text):
                rule_name = match.group(1).strip()[:120]
                if rule_name:
                    concepts.append(
                        Concept(
                            name=rule_name,
                            category=ConceptCategory.RULE,
                            source_node_ids=[node.id],
                            mention_count=1,
                        )
                    )

            for match in PROC_PATTERN.finditer(text):
                proc_name = match.group(1).strip()[:120]
                if proc_name:
                    concepts.append(
                        Concept(
                            name=proc_name,
                            category=ConceptCategory.PROCESS,
                            source_node_ids=[node.id],
                            mention_count=1,
                        )
                    )

        return concepts
