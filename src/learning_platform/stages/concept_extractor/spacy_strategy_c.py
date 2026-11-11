from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import math
import re
from typing import TYPE_CHECKING, ClassVar, Iterable, Sequence

import spacy
from spacy.language import Language
from spacy.tokens import Doc, Span, Token

from learning_platform.models.annotation import Annotation
from learning_platform.models.concept import Concept, ConceptCategory
from learning_platform.models.document import (
    CanonicalDocument,
    Definition,
    Equation,
)
from learning_platform.stages.concept_extractor._helpers import plain_text
from learning_platform.stages.concept_extractor.strategy import (
    ConceptExtractionStrategy,
)

if TYPE_CHECKING:
    from learning_platform.models.learning_unit import LearningUnit


class CandidateSource(StrEnum):
    """
    Evidence source for a candidate.

    The distinction matters because not all NLP evidence has the same
    reliability.
    """

    DEFINITION = "definition"
    FORMULA = "formula"
    DEFINITION_PATTERN = "definition_pattern"
    ENTITY = "entity"
    NOUN_CHUNK = "noun_chunk"
    SKILL = "skill"


@dataclass(slots=True, frozen=True)
class Candidate:
    """A single piece of concept evidence."""

    name: str
    category: ConceptCategory
    node_id: str
    source_type: CandidateSource


@dataclass(slots=True)
class CandidateStats:
    """
    Aggregated evidence for one canonical concept.

    A candidate is keyed by canonical name + category. We retain multiple
    pieces of evidence so scoring can distinguish:

        "foo" mentioned twice
        from
        "foo" defined + mentioned + used as an entity
    """

    canonical_name: str
    display_name: str
    category: ConceptCategory

    node_ids: set[str] = field(default_factory=set)
    occurrences: int = 0
    sources: set[CandidateSource] = field(default_factory=set)

    # Number of occurrences by evidence source.
    source_counts: dict[CandidateSource, int] = field(default_factory=dict)

    # First appearance in the source document.
    first_node_index: int | None = None

    def add(
        self,
        candidate: Candidate,
        *,
        node_index: int | None = None,
    ) -> None:
        self.occurrences += 1
        self.node_ids.add(candidate.node_id)
        self.sources.add(candidate.source_type)

        self.source_counts[candidate.source_type] = (
            self.source_counts.get(candidate.source_type, 0) + 1
        )

        if node_index is not None:
            if self.first_node_index is None:
                self.first_node_index = node_index
            else:
                self.first_node_index = min(
                    self.first_node_index,
                    node_index,
                )


class SpacyConceptStrategy(ConceptExtractionStrategy):
    """
    Production-oriented concept extractor for educational content.

    Extraction is deliberately evidence-driven.

    Strong evidence:
        - explicit Definition nodes
        - explicit Formula nodes
        - textual definition patterns

    Medium evidence:
        - named entities
        - repeated domain noun phrases
        - skills

    Weak evidence:
        - isolated noun chunks

    The extractor is intentionally conservative. A learning platform is
    generally better served by returning fewer high-quality concepts than
    hundreds of generic phrases such as:

        "example"
        "problem"
        "method"
        "result"
        "system"
        "way"
    """

    # ------------------------------------------------------------------
    # spaCy configuration
    # ------------------------------------------------------------------

    DEFAULT_MODEL: ClassVar[str] = "en_core_web_sm"
    DEFAULT_BATCH_SIZE: ClassVar[int] = 64

    REQUIRED_PIPELINES: ClassVar[frozenset[str]] = frozenset(
        {
            "parser",
            "ner",
        }
    )

    # ------------------------------------------------------------------
    # Entity mapping
    # ------------------------------------------------------------------

    RELEVANT_ENTITIES: ClassVar[dict[str, ConceptCategory]] = {
        "ORG": ConceptCategory.VOCABULARY,
        "PRODUCT": ConceptCategory.VOCABULARY,
        "LAW": ConceptCategory.RULE,
        "WORK_OF_ART": ConceptCategory.CONCEPT,
        "EVENT": ConceptCategory.PROCESS,
        "FAC": ConceptCategory.CONCEPT,
        "GPE": ConceptCategory.CONCEPT,
    }

    # ------------------------------------------------------------------
    # Evidence policy
    # ------------------------------------------------------------------

    AUTHORITATIVE_SOURCES: ClassVar[frozenset[CandidateSource]] = frozenset(
        {
            CandidateSource.DEFINITION,
            CandidateSource.FORMULA,
        }
    )

    HIGH_CONFIDENCE_SOURCES: ClassVar[frozenset[CandidateSource]] = frozenset(
        {
            CandidateSource.DEFINITION,
            CandidateSource.FORMULA,
            CandidateSource.DEFINITION_PATTERN,
        }
    )

    SOURCE_WEIGHTS: ClassVar[dict[CandidateSource, float]] = {
        CandidateSource.DEFINITION: 1.00,
        CandidateSource.FORMULA: 1.00,
        CandidateSource.DEFINITION_PATTERN: 0.90,
        CandidateSource.SKILL: 0.70,
        CandidateSource.ENTITY: 0.60,
        CandidateSource.NOUN_CHUNK: 0.30,
    }

    # ------------------------------------------------------------------
    # Generic vocabulary suppression
    # ------------------------------------------------------------------

    GENERIC_NOUNS: ClassVar[frozenset[str]] = frozenset(
        {
            "amount",
            "answer",
            "aspect",
            "case",
            "cases",
            "concept",
            "example",
            "examples",
            "fact",
            "facts",
            "form",
            "forms",
            "idea",
            "ideas",
            "instance",
            "instances",
            "item",
            "items",
            "kind",
            "kinds",
            "level",
            "levels",
            "method",
            "methods",
            "number",
            "numbers",
            "part",
            "parts",
            "pattern",
            "patterns",
            "problem",
            "problems",
            "process",
            "processes",
            "question",
            "questions",
            "reason",
            "reasons",
            "result",
            "results",
            "section",
            "sections",
            "step",
            "steps",
            "stuff",
            "system",
            "systems",
            "thing",
            "things",
            "type",
            "types",
            "value",
            "values",
            "way",
            "ways",
        }
    )

    # ------------------------------------------------------------------
    # Linguistic configuration
    # ------------------------------------------------------------------

    BOUNDARY_POS: ClassVar[frozenset[str]] = frozenset(
        {
            "DET",
            "PRON",
            "PUNCT",
        }
    )

    NON_SKILL_VERBS: ClassVar[frozenset[str]] = frozenset(
        {
            "be",
            "become",
            "contain",
            "consist",
            "do",
            "exist",
            "have",
            "include",
            "involve",
            "mean",
            "represent",
            "seem",
        }
    )

    SKILL_PREPOSITIONS: ClassVar[frozenset[str]] = frozenset(
        {
            "about",
            "against",
            "at",
            "by",
            "for",
            "from",
            "into",
            "on",
            "over",
            "through",
            "to",
            "with",
        }
    )

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    FREQ_SCALE: ClassVar[float] = 2.5
    COVERAGE_SCALE: ClassVar[float] = 2.0

    FREQUENCY_WEIGHT: ClassVar[float] = 0.25
    COVERAGE_WEIGHT: ClassVar[float] = 0.30
    SOURCE_WEIGHT: ClassVar[float] = 0.25
    QUALITY_WEIGHT: ClassVar[float] = 0.20

    DEFAULT_MIN_SCORE: ClassVar[float] = 0.40

    # ------------------------------------------------------------------
    # Candidate shape limits
    # ------------------------------------------------------------------

    MAX_NOUN_CHUNK_TOKENS: ClassVar[int] = 6
    MAX_SKILL_TOKENS: ClassVar[int] = 7
    MAX_DEFINITION_TERM_CHARS: ClassVar[int] = 80

    # ------------------------------------------------------------------
    # Definition patterns
    # ------------------------------------------------------------------

    DEFINITION_PATTERNS: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(
            r"""
            \b
            (?P<term>[A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-]{1,78}?)
            \s+
            (?:is|are)
            \s+
            (?:defined\s+as|known\s+as|referred\s+to\s+as)
            \b
            """,
            re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            \b
            (?P<term>[A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-]{1,78}?)
            \s+
            (?:is|are)
            \s+
            (?:a|an|the)
            \s+
            (?:type|kind|form|method|process|technique|system|model|algorithm)
            \b
            """,
            re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            \b
            (?:
                the\s+
            )?
            (?P<term>[A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-]{1,78}?)
            \s+
            (?:refers\s+to|means|denotes)
            \b
            """,
            re.IGNORECASE | re.VERBOSE,
        ),
    )

    def __init__(
        self,
        nlp: Language,
        *,
        min_score: float = DEFAULT_MIN_SCORE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        if not isinstance(nlp, Language):
            raise TypeError("nlp must be a spaCy Language instance")

        if not 0.0 <= min_score <= 1.0:
            raise ValueError(
                "min_score must be between 0.0 and 1.0"
            )

        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero")

        self._validate_pipeline(nlp)

        self.nlp = nlp
        self.min_score = min_score
        self.batch_size = batch_size

    @classmethod
    def from_model(
        cls,
        model_name: str = DEFAULT_MODEL,
        *,
        min_score: float = DEFAULT_MIN_SCORE,
        batch_size: int = DEFAULT_BATCH_SIZE,
        disable: Sequence[str] | None = None,
    ) -> SpacyConceptStrategy:
        """
        Construct the extractor from a spaCy model.

        The model should normally be created once and injected into the
        strategy. Do not instantiate this inside extract().
        """

        nlp = spacy.load(
            model_name,
            disable=list(disable or ()),
        )

        return cls(
            nlp,
            min_score=min_score,
            batch_size=batch_size,
        )

    @classmethod
    def from_blank(
        cls,
        *,
        min_score: float = DEFAULT_MIN_SCORE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> SpacyConceptStrategy:
        """
        Convenience constructor for explicitly assembled pipelines.

        This is mostly useful for tests/custom pipelines. A blank English
        pipeline does not provide parser/NER components, so callers must
        add them before constructing the strategy.
        """

        nlp = spacy.blank("en")

        return cls(
            nlp,
            min_score=min_score,
            batch_size=batch_size,
        )

    @staticmethod
    def _validate_pipeline(nlp: Language) -> None:
        """
        Validate only components actually required by this extractor.

        Parser is required for noun chunks and dependency-based skills.
        NER is required for entity extraction.
        """

        missing = (
            SpacyConceptStrategy.REQUIRED_PIPELINES
            - set(nlp.pipe_names)
        )

        if missing:
            raise ValueError(
                "spaCy pipeline is missing required components: "
                f"{sorted(missing)}. "
                f"Available components: {nlp.pipe_names}"
            )

    # ==================================================================
    # PUBLIC EXTRACTION API
    # ==================================================================

    def extract(
        self,
        document: CanonicalDocument,
        annotations: list[Annotation],
        units: list[LearningUnit],
    ) -> list[Concept]:
        """
        Extract concepts from a canonical document.

        annotations and units are intentionally accepted because they are
        part of the strategy contract. They can later be used as additional
        evidence without changing the public API.
        """

        del annotations
        del units

        if not document.nodes:
            return []

        node_order = {
            node.id: index
            for index, node in enumerate(document.nodes)
        }

        candidates: list[Candidate] = []

        # Strong structural evidence first.
        candidates.extend(
            self._extract_explicit_nodes(document)
        )

        # Linguistic evidence.
        candidates.extend(
            self._extract_text_nodes(document, node_order)
        )

        if not candidates:
            return []

        aggregated = self._aggregate_candidates(
            candidates,
            node_order,
        )

        return self._score_and_filter(
            aggregated,
            node_order,
        )

    # ==================================================================
    # STAGE 1 — EXPLICIT STRUCTURAL EXTRACTION
    # ==================================================================

    def _extract_explicit_nodes(
        self,
        document: CanonicalDocument,
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for node in document.nodes:
            if isinstance(node.content, Definition):
                term = self._normalize_display_name(
                    node.content.term
                )

                if not self._is_valid_candidate_name(term):
                    continue

                candidates.append(
                    Candidate(
                        name=term,
                        category=ConceptCategory.VOCABULARY,
                        node_id=node.id,
                        source_type=CandidateSource.DEFINITION,
                    )
                )

            elif isinstance(node.content, Equation):
                label = self._normalize_display_name(
                    node.content.label
                )

                # Do not manufacture "Equation (Page N)" concepts.
                # An unlabeled equation is mathematical content, not
                # necessarily a teachable named concept.
                if not label:
                    continue

                if not self._is_valid_candidate_name(label):
                    continue

                candidates.append(
                    Candidate(
                        name=label,
                        category=ConceptCategory.FORMULA,
                        node_id=node.id,
                        source_type=CandidateSource.FORMULA,
                    )
                )

        return candidates

    # ==================================================================
    # STAGE 1 — TEXT EXTRACTION
    # ==================================================================

    def _extract_text_nodes(
        self,
        document: CanonicalDocument,
        node_order: dict[str, int],
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        texts: list[str] = []
        node_ids: list[str] = []

        for node in document.nodes:
            text = plain_text(node)

            if not text:
                continue

            text = text.strip()

            if not text:
                continue

            texts.append(text)
            node_ids.append(node.id)

        if not texts:
            return []

        docs = self.nlp.pipe(
            texts,
            batch_size=self.batch_size,
        )

        for doc, node_id in zip(
            docs,
            node_ids,
            strict=True,
        ):
            if self._is_low_information_node(doc):
                continue

            # ----------------------------------------------------------
            # 1. Explicit textual definitions
            # ----------------------------------------------------------

            candidates.extend(
                self._extract_definition_patterns(
                    doc,
                    node_id,
                )
            )

            # ----------------------------------------------------------
            # 2. Named entities
            # ----------------------------------------------------------

            candidates.extend(
                self._extract_entities(
                    doc,
                    node_id,
                )
            )

            # ----------------------------------------------------------
            # 3. Domain noun phrases
            # ----------------------------------------------------------

            candidates.extend(
                self._extract_noun_chunks(
                    doc,
                    node_id,
                )
            )

            # ----------------------------------------------------------
            # 4. Skills / actions
            # ----------------------------------------------------------

            candidates.extend(
                self._extract_skills(
                    doc,
                    node_id,
                )
            )

        return candidates

    # ==================================================================
    # DEFINITION PATTERNS
    # ==================================================================

    def _extract_definition_patterns(
        self,
        doc: Doc,
        node_id: str,
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for pattern in self.DEFINITION_PATTERNS:
            for match in pattern.finditer(doc.text):
                term = self._normalize_display_name(
                    match.group("term")
                )

                if not self._is_valid_definition_term(term):
                    continue

                candidates.append(
                    Candidate(
                        name=term,
                        category=ConceptCategory.CONCEPT,
                        node_id=node_id,
                        source_type=CandidateSource.DEFINITION_PATTERN,
                    )
                )

        return candidates

    # ==================================================================
    # ENTITY EXTRACTION
    # ==================================================================

    def _extract_entities(
        self,
        doc: Doc,
        node_id: str,
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for entity in doc.ents:
            category = self.RELEVANT_ENTITIES.get(
                entity.label_
            )

            if category is None:
                continue

            name = self._normalize_display_name(
                entity.text
            )

            if not self._is_valid_candidate_name(name):
                continue

            candidates.append(
                Candidate(
                    name=name,
                    category=category,
                    node_id=node_id,
                    source_type=CandidateSource.ENTITY,
                )
            )

        return candidates

    # ==================================================================
    # NOUN CHUNK EXTRACTION
    # ==================================================================

    def _extract_noun_chunks(
        self,
        doc: Doc,
        node_id: str,
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for chunk in doc.noun_chunks:
            clean_span = self._trim_chunk_span(chunk)

            if clean_span is None:
                continue

            if len(clean_span) > self.MAX_NOUN_CHUNK_TOKENS:
                continue

            if not self._is_valid_term_structure(clean_span):
                continue

            name = self._normalize_display_name(
                clean_span.text
            )

            if not self._is_valid_candidate_name(name):
                continue

            # Generic one-word nouns should not become concepts merely
            # because spaCy found them as noun chunks.
            if self._is_generic_noun_phrase(clean_span):
                continue

            candidates.append(
                Candidate(
                    name=name,
                    category=ConceptCategory.CONCEPT,
                    node_id=node_id,
                    source_type=CandidateSource.NOUN_CHUNK,
                )
            )

        return candidates

    # ==================================================================
    # SKILL EXTRACTION
    # ==================================================================

    def _extract_skills(
        self,
        doc: Doc,
        node_id: str,
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for token in doc:
            skill = self._extract_skill(token)

            if skill is None:
                continue

            if not self._is_valid_candidate_name(skill):
                continue

            candidates.append(
                Candidate(
                    name=skill,
                    category=ConceptCategory.SKILL,
                    node_id=node_id,
                    source_type=CandidateSource.SKILL,
                )
            )

        return candidates

    def _extract_skill(
        self,
        token: Token,
    ) -> str | None:
        """
        Extract useful instructional actions.

        Examples:

            "calculate the derivative"
                -> "calculate the derivative"

            "analyze the dataset"
                -> "analyze the dataset"

            "work with matrices"
                -> "work with matrices"

        We deliberately reject verbs without an explicit learning target.
        """

        if token.pos_ != "VERB":
            return None

        lemma = token.lemma_.lower()

        if lemma in self.NON_SKILL_VERBS:
            return None

        # Avoid auxiliary constructions.
        if token.dep_ in {"aux", "auxpass"}:
            return None

        target: Token | None = None

        # Direct object.
        for child in token.children:
            if child.dep_ in {"dobj", "obj"}:
                target = child
                break

        # Prepositional object.
        if target is None:
            for prep in token.children:
                if prep.dep_ != "prep":
                    continue

                if prep.lemma_.lower() not in self.SKILL_PREPOSITIONS:
                    continue

                pobj = next(
                    (
                        child
                        for child in prep.children
                        if child.dep_ == "pobj"
                    ),
                    None,
                )

                if pobj is not None:
                    # Include the preposition because:
                    #
                    # work with matrices
                    #
                    # is semantically different from:
                    #
                    # work matrices
                    #
                    target = prep
                    break

        if target is None:
            return None

        phrase = self._extract_object_phrase(target)

        if not phrase:
            return None

        result = f"{lemma} {phrase}"

        tokens = result.split()

        if not 2 <= len(tokens) <= self.MAX_SKILL_TOKENS:
            return None

        # Avoid skills that are effectively just a generic noun.
        if len(tokens) == 2:
            if tokens[1].casefold() in self.GENERIC_NOUNS:
                return None

        return result

    @staticmethod
    def _extract_object_phrase(
        target: Token,
    ) -> str:
        """
        Extract an object subtree while removing obvious layout noise.

        For a preposition target, include the preposition itself but not
        punctuation.
        """

        tokens = [
            token
            for token in target.subtree
            if not token.is_punct
            and not token.is_space
        ]

        return " ".join(
            token.text
            for token in tokens
        ).strip()

    # ==================================================================
    # STAGE 2 — NORMALIZATION
    # ==================================================================

    @staticmethod
    def _normalize_display_name(name: str) -> str:
        """
        Normalize whitespace without destroying technical casing.
        """

        return re.sub(
            r"\s+",
            " ",
            name.strip(),
        )

    @classmethod
    def _canonicalize(cls, name: str) -> str:
        """
        Canonical identity used for aggregation.

        We intentionally do not stem or lemmatize concept names because
        those operations can incorrectly merge distinct technical terms.
        """

        return cls._normalize_display_name(
            name
        ).casefold()

    @classmethod
    def _is_valid_candidate_name(
        cls,
        name: str,
    ) -> bool:
        clean = cls._normalize_display_name(name)

        if len(clean) < 2:
            return False

        if len(clean) > cls.MAX_DEFINITION_TERM_CHARS:
            return False

        if not any(
            char.isalnum()
            for char in clean
        ):
            return False

        # Reject strings consisting almost entirely of URLs.
        if re.fullmatch(
            r"https?://\S+",
            clean,
            re.IGNORECASE,
        ):
            return False

        return True

    @classmethod
    def _is_valid_definition_term(
        cls,
        term: str,
    ) -> bool:
        if not cls._is_valid_candidate_name(term):
            return False

        words = term.split()

        if not 1 <= len(words) <= 8:
            return False

        # Definition regexes can accidentally capture leading prose.
        # Reject terms ending in common sentence words.
        if words[-1].casefold() in {
            "the",
            "a",
            "an",
            "is",
            "are",
            "of",
            "to",
        }:
            return False

        return True

    # ==================================================================
    # STAGE 2 — AGGREGATION
    # ==================================================================

    def _aggregate_candidates(
        self,
        candidates: Iterable[Candidate],
        node_order: dict[str, int],
    ) -> dict[
        tuple[str, ConceptCategory],
        CandidateStats,
    ]:
        aggregated: dict[
            tuple[str, ConceptCategory],
            CandidateStats,
        ] = {}

        for candidate in candidates:
            name = self._normalize_display_name(
                candidate.name
            )

            if not self._is_valid_candidate_name(name):
                continue

            canonical = self._canonicalize(name)

            key = (
                canonical,
                candidate.category,
            )

            stats = aggregated.get(key)

            if stats is None:
                stats = CandidateStats(
                    canonical_name=canonical,
                    display_name=name,
                    category=candidate.category,
                )

                aggregated[key] = stats

            stats.add(
                candidate,
                node_index=node_order.get(
                    candidate.node_id
                ),
            )

            # Authoritative sources determine display casing.
            if candidate.source_type in self.AUTHORITATIVE_SOURCES:
                stats.display_name = name

        return aggregated

    # ==================================================================
    # STAGE 3 — SCORING
    # ==================================================================

    def _calculate_score(
        self,
        stats: CandidateStats,
    ) -> float:
        """
        Calculate a bounded [0, 1] confidence score.

        Important distinction:

            frequency != confidence

        A generic phrase repeated 10 times in one paragraph is not
        necessarily a concept.

        Cross-node coverage and evidence diversity are therefore more
        valuable than raw frequency.
        """

        frequency_signal = min(
            math.log1p(stats.occurrences)
            / self.FREQ_SCALE,
            1.0,
        )

        coverage_signal = min(
            math.log1p(len(stats.node_ids))
            / self.COVERAGE_SCALE,
            1.0,
        )

        source_signal = self._calculate_source_signal(
            stats
        )

        quality_signal = self._calculate_quality_signal(
            stats
        )

        score = (
            self.FREQUENCY_WEIGHT * frequency_signal
            + self.COVERAGE_WEIGHT * coverage_signal
            + self.SOURCE_WEIGHT * source_signal
            + self.QUALITY_WEIGHT * quality_signal
        )

        return min(
            max(score, 0.0),
            1.0,
        )

    def _calculate_source_signal(
        self,
        stats: CandidateStats,
    ) -> float:
        if not stats.sources:
            return 0.0

        weighted_sources = sorted(
            (
                self.SOURCE_WEIGHTS.get(
                    source,
                    0.0,
                )
                for source in stats.sources
            ),
            reverse=True,
        )

        # Diminishing returns for additional evidence sources.
        signal = 0.0

        for index, weight in enumerate(
            weighted_sources
        ):
            signal += weight / (index + 1)

        return min(
            signal / 1.5,
            1.0,
        )

    def _calculate_quality_signal(
        self,
        stats: CandidateStats,
    ) -> float:
        """
        Reward strong evidence combinations.

        Examples:

            DEFINITION
                -> 1.0

            DEFINITION_PATTERN + NOUN_CHUNK
                -> high

            ENTITY + NOUN_CHUNK
                -> moderate

            NOUN_CHUNK only
                -> low
        """

        if stats.sources & self.AUTHORITATIVE_SOURCES:
            return 1.0

        if CandidateSource.DEFINITION_PATTERN in stats.sources:
            return 0.90

        if (
            CandidateSource.ENTITY in stats.sources
            and CandidateSource.NOUN_CHUNK in stats.sources
        ):
            return 0.75

        if (
            CandidateSource.SKILL in stats.sources
            and CandidateSource.NOUN_CHUNK in stats.sources
        ):
            return 0.70

        if CandidateSource.ENTITY in stats.sources:
            return 0.60

        if CandidateSource.SKILL in stats.sources:
            return 0.55

        if CandidateSource.NOUN_CHUNK in stats.sources:
            return 0.25

        return 0.0

    # ==================================================================
    # STAGE 3 — FILTERING
    # ==================================================================

    def _score_and_filter(
        self,
        aggregated: dict[
            tuple[str, ConceptCategory],
            CandidateStats,
        ],
        node_order: dict[str, int],
    ) -> list[Concept]:
        accepted: list[
            tuple[CandidateStats, float]
        ] = []

        for stats in aggregated.values():
            if not self._should_consider(stats):
                continue

            # Explicit structural evidence is authoritative.
            if stats.sources & self.AUTHORITATIVE_SOURCES:
                accepted.append(
                    (
                        stats,
                        1.0,
                    )
                )
                continue

            score = self._calculate_score(stats)

            if score < self.min_score:
                continue

            accepted.append(
                (
                    stats,
                    score,
                )
            )

        # Stable pedagogical ordering:
        #
        # 1. source document order
        # 2. higher confidence
        # 3. lexical fallback
        accepted.sort(
            key=lambda item: (
                item[0].first_node_index
                if item[0].first_node_index is not None
                else math.inf,
                -item[1],
                item[0].canonical_name,
            )
        )

        concepts: list[Concept] = []

        for stats, _score in accepted:
            source_node_ids = sorted(
                stats.node_ids,
                key=lambda node_id: node_order.get(
                    node_id,
                    math.inf,
                ),
            )

            concepts.append(
                Concept(
                    name=stats.display_name,
                    category=stats.category,
                    source_node_ids=source_node_ids,
                )
            )

        return concepts

    def _should_consider(
        self,
        stats: CandidateStats,
    ) -> bool:
        """
        Apply cheap deterministic filters before scoring.
        """

        if not stats.display_name:
            return False

        # A noun chunk occurring once in one node is weak evidence.
        if stats.sources == {
            CandidateSource.NOUN_CHUNK
        }:
            if (
                len(stats.node_ids) < 2
                and stats.occurrences < 2
            ):
                return False

        # A skill occurring only once should generally not become a
        # curriculum concept unless supported by another source.
        if stats.sources == {
            CandidateSource.SKILL
        }:
            if (
                len(stats.node_ids) == 1
                and stats.occurrences == 1
            ):
                return False

        # A single generic-looking noun should never survive.
        if self._is_generic_display_name(
            stats.display_name
        ):
            return False

        return True

    # ==================================================================
    # LINGUISTIC HELPERS
    # ==================================================================

    def _trim_chunk_span(
        self,
        chunk: Span,
    ) -> Span | None:
        start = chunk.start
        end = chunk.end

        while (
            start < end
            and chunk.doc[start].pos_
            in self.BOUNDARY_POS
        ):
            start += 1

        while (
            end > start
            and chunk.doc[end - 1].pos_
            in self.BOUNDARY_POS
        ):
            end -= 1

        if start >= end:
            return None

        return chunk.doc[start:end]

    @classmethod
    def _is_valid_term_structure(
        cls,
        span: Span,
    ) -> bool:
        if not span:
            return False

        # Must contain at least one lexical noun.
        if not any(
            token.pos_ in {"NOUN", "PROPN"}
            for token in span
        ):
            return False

        # Reject all-number expressions.
        compact = span.text.replace(
            " ",
            "",
        )

        if compact.isdigit():
            return False

        # Do not allow conjunctions/prepositions at the edges.
        if span[0].pos_ in {
            "CCONJ",
            "ADP",
        }:
            return False

        if span[-1].pos_ in {
            "CCONJ",
            "ADP",
        }:
            return False

        # A noun phrase headed by a generic noun is usually not
        # educationally meaningful.
        if (
            span.root.lemma_.casefold()
            in cls.GENERIC_NOUNS
        ):
            return False

        return True

    @classmethod
    def _is_generic_noun_phrase(
        cls,
        span: Span,
    ) -> bool:
        """
        More conservative than simply checking the root.

        "method" -> reject

        "Newton method" -> keep

        "optimization method" -> potentially keep
        """

        if len(span) == 1:
            token = span[0]

            return (
                token.pos_ == "NOUN"
                and token.lemma_.casefold()
                in cls.GENERIC_NOUNS
            )

        # If a multi-word phrase contains a distinctive proper noun,
        # keep it even if its head is generic.
        if any(
            token.pos_ == "PROPN"
            for token in span
        ):
            return False

        return (
            span.root.lemma_.casefold()
            in cls.GENERIC_NOUNS
        )

    @classmethod
    def _is_generic_display_name(
        cls,
        name: str,
    ) -> bool:
        words = name.casefold().split()

        if len(words) != 1:
            return False

        return words[0] in cls.GENERIC_NOUNS

    @staticmethod
    def _is_low_information_node(
        doc: Doc,
    ) -> bool:
        """
        Only reject genuinely empty/noise nodes.

        Do NOT use stop-word ratios here. Short instructional sentences
        such as:

            "Calculate the derivative."

        are extremely valuable for skill extraction.
        """

        lexical_tokens = [
            token
            for token in doc
            if not token.is_space
            and not token.is_punct
        ]

        return len(lexical_tokens) <= 1