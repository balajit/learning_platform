from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, Mapping

import spacy
from spacy.language import Language
from spacy.tokens import Doc, Span, Token

from learning_platform.models.annotation import Annotation
from learning_platform.models.concept import Concept, ConceptCategory
from learning_platform.models.document import CanonicalDocument, Definition, Equation
from learning_platform.stages.concept_extractor._helpers import plain_text
from learning_platform.stages.concept_extractor.strategy import ConceptExtractionStrategy

if TYPE_CHECKING:
    from learning_platform.models.learning_unit import LearningUnit


class CandidateSource(StrEnum):
    DEFINITION = "definition"
    DEFINITION_PATTERN = "definition_pattern"
    FORMULA = "formula"
    ENTITY = "entity"
    APPOSITION = "apposition"
    NOUN_CHUNK = "noun_chunk"
    SKILL = "skill"


@dataclass(frozen=True)
class Candidate:
    """A single piece of evidence for a potential learning concept."""

    name: str
    category: ConceptCategory
    node_id: str
    source_type: CandidateSource


@dataclass
class CandidateStats:
    """Aggregated evidence for one canonical term/category pair."""

    display_name: str
    category: ConceptCategory
    node_ids: set[str] = field(default_factory=set)
    occurrences: int = 0
    sources: set[CandidateSource] = field(default_factory=set)


class SpacyConceptStrategy(ConceptExtractionStrategy):
    """Evidence-driven concept extraction implementation."""

    RELEVANT_ENTITIES: ClassVar[Mapping[str, ConceptCategory]] = {
        "ORG": ConceptCategory.VOCABULARY,
        "PRODUCT": ConceptCategory.VOCABULARY,
        "LAW": ConceptCategory.RULE,
        "WORK_OF_ART": ConceptCategory.CONCEPT,
        "EVENT": ConceptCategory.PROCESS,
    }

    BOUNDARY_POS: ClassVar[frozenset[str]] = frozenset({"DET", "PRON", "PUNCT"})

    GENERIC_NOUNS: ClassVar[frozenset[str]] = frozenset(
        {
            "thing", "things", "example", "examples", "way", "ways",
            "type", "types", "kind", "kinds", "part", "parts",
            "aspect", "aspects", "section", "sections", "amount",
            "number", "item", "items", "point", "points", "step",
            "steps", "question", "questions",
        }
    )

    NON_SKILL_VERBS: ClassVar[frozenset[str]] = frozenset(
        {
            "be", "have", "do", "seem", "appear", "contain",
            "include", "represent", "consist", "involve", "mean",
            "refer", "describe",
        }
    )

    ACTION_VERBS: ClassVar[frozenset[str]] = frozenset(
        {
            "calculate", "compute", "derive", "determine", "evaluate",
            "solve", "identify", "classify", "compare", "contrast",
            "construct", "create", "apply", "implement", "analyze",
            "analyse", "interpret", "estimate", "measure", "predict",
            "demonstrate", "prove", "find", "convert", "transform",
            "plot", "design", "configure", "install", "execute", "run",
        }
    )

    SOURCE_WEIGHTS: ClassVar[Mapping[CandidateSource, float]] = {
        CandidateSource.DEFINITION: 1.00,
        CandidateSource.FORMULA: 1.00,
        CandidateSource.DEFINITION_PATTERN: 0.90,
        CandidateSource.APPOSITION: 0.75,
        CandidateSource.SKILL: 0.70,
        CandidateSource.ENTITY: 0.55,
        CandidateSource.NOUN_CHUNK: 0.25,
    }

    AUTHORITATIVE_SOURCES: ClassVar[frozenset[CandidateSource]] = frozenset(
        {
            CandidateSource.DEFINITION,
            CandidateSource.FORMULA,
        }
    )

    FREQ_SCALE: ClassVar[float] = 2.5
    COVERAGE_SCALE: ClassVar[float] = 2.0

    FREQUENCY_WEIGHT: ClassVar[float] = 0.25
    COVERAGE_WEIGHT: ClassVar[float] = 0.45
    EVIDENCE_WEIGHT: ClassVar[float] = 0.30

    MAX_TERM_WORDS: ClassVar[int] = 6
    MAX_SKILL_WORDS: ClassVar[int] = 6

    def __init__(
        self,
        nlp: Language | str | None = None,
        *,
        model_name: str | None = None,
        min_score: float = 0.35,
    ) -> None:
        if not 0.0 <= min_score <= 1.0:
            raise ValueError("min_score must be between 0.0 and 1.0")

        # Handle string passed via positional argument or model_name keyword argument
        resolved_model = model_name or (nlp if isinstance(nlp, str) else None)

        if resolved_model is not None:
            loaded_nlp = spacy.load(resolved_model)
        elif isinstance(nlp, Language):
            loaded_nlp = nlp
        else:
            # Fallback default if initialized with no arguments
            loaded_nlp = spacy.load("en_core_web_sm")

        self._validate_pipeline(loaded_nlp)
        self.nlp = loaded_nlp
        self.min_score = min_score

    @classmethod
    def from_model(
        cls,
        model_name: str = "en_core_web_sm",
        *,
        min_score: float = 0.35,
    ) -> SpacyConceptStrategy:
        """Explicit factory method for loading via model name string."""
        return cls(model_name=model_name, min_score=min_score)

    @staticmethod
    def _validate_pipeline(nlp: Language) -> None:
        pipe_names = set(nlp.pipe_names)
        missing: list[str] = []

        if "parser" not in pipe_names:
            missing.append("parser")
        if "ner" not in pipe_names:
            missing.append("ner")

        has_pos = bool({"tagger", "morphologizer", "transformer"} & pipe_names)
        if not has_pos:
            missing.append("POS tagger/morphologizer")

        if missing:
            raise ValueError(
                "spaCy pipeline is missing required capabilities: "
                + ", ".join(missing)
                + f". Loaded pipeline: {nlp.pipe_names}"
            )

    def extract(
        self,
        document: CanonicalDocument,
        annotations: list[Annotation],
        units: list[LearningUnit],
    ) -> list[Concept]:
        del annotations, units

        node_order = {node.id: index for index, node in enumerate(document.nodes)}

        candidates: list[Candidate] = []
        candidates.extend(self._extract_explicit_nodes(document))
        candidates.extend(self._extract_text_nodes(document))

        aggregated = self._aggregate_candidates(candidates)
        return self._score_and_filter(aggregated, node_order)

    # ==================================================================
    # STAGE 1 — STRUCTURED EXTRACTION
    # ==================================================================

    def _extract_explicit_nodes(self, document: CanonicalDocument) -> list[Candidate]:
        candidates: list[Candidate] = []

        for node in document.nodes:
            content = node.content

            if isinstance(content, Definition):
                term = self._clean_display_name(content.term)
                if self._is_valid_candidate_name(term):
                    candidates.append(
                        Candidate(
                            name=term,
                            category=ConceptCategory.VOCABULARY,
                            node_id=node.id,
                            source_type=CandidateSource.DEFINITION,
                        )
                    )

            elif isinstance(content, Equation):
                label = self._clean_display_name(content.label)
                if label and self._is_valid_candidate_name(label):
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
    # STAGE 2 — TEXT EXTRACTION
    # ==================================================================

    def _extract_text_nodes(self, document: CanonicalDocument) -> list[Candidate]:
        node_tuples: list[tuple[str, str]] = []

        for node in document.nodes:
            text = plain_text(node)
            if text and text.strip():
                node_tuples.append((text.strip(), node.id))

        if not node_tuples:
            return []

        candidates: list[Candidate] = []
        stream = ((text, node_id) for text, node_id in node_tuples)

        for doc, node_id in self.nlp.pipe(stream, batch_size=64, as_tuples=True):
            if self._is_low_information_node(doc):
                continue

            candidates.extend(self._extract_definition_patterns(doc, node_id))
            candidates.extend(self._extract_appositions(doc, node_id))
            candidates.extend(self._extract_entities(doc, node_id))
            candidates.extend(self._extract_noun_chunks(doc, node_id))
            candidates.extend(self._extract_skills(doc, node_id))

        return candidates

    # ==================================================================
    # DEFINITION EXTRACTION
    # ==================================================================

    def _extract_definition_patterns(
        self, doc: Doc, node_id: str
    ) -> list[Candidate]:
        candidates: list[Candidate] = []

        for token in doc:
            lemma = token.lemma_.lower()
            if lemma not in {"be", "refer", "define"}:
                continue

            if lemma == "be":
                subject = self._find_subject(token)
                if subject is None:
                    continue
                if not self._looks_like_definition_predicate(token):
                    continue

                phrase = self._clean_term_from_token(subject)
                if self._is_valid_concept_term(phrase):
                    candidates.append(
                        Candidate(
                            name=phrase,
                            category=ConceptCategory.CONCEPT,
                            node_id=node_id,
                            source_type=CandidateSource.DEFINITION_PATTERN,
                        )
                    )

            elif lemma == "refer":
                subject = self._find_subject(token)
                if subject is None:
                    continue

                phrase = self._clean_term_from_token(subject)
                if self._is_valid_concept_term(phrase):
                    candidates.append(
                        Candidate(
                            name=phrase,
                            category=ConceptCategory.CONCEPT,
                            node_id=node_id,
                            source_type=CandidateSource.DEFINITION_PATTERN,
                        )
                    )

        return candidates

    @staticmethod
    def _find_subject(token: Token) -> Token | None:
        for child in token.children:
            if child.dep_ in {"nsubj", "nsubjpass"}:
                return child
        return None

    @staticmethod
    def _looks_like_definition_predicate(token: Token) -> bool:
        for child in token.children:
            if child.dep_ in {"attr", "acomp", "oprd"}:
                return True
            if child.dep_ == "advmod" and child.lemma_.lower() in {
                "typically", "generally", "commonly", "formally"
            }:
                return True
            if child.dep_ == "xcomp":
                return True

        for descendant in token.subtree:
            if descendant.lemma_.lower() == "define":
                return True

        return False

    def _clean_term_from_token(self, token: Token) -> str:
        span = self._subject_span(token)
        if span is None or not span.text.strip():
            return self._clean_display_name(token.text)
        return self._clean_display_name(span.text)

    @staticmethod
    def _subject_span(token: Token) -> Span | None:
        doc = token.doc
        # Check if token belongs to an existing noun chunk first
        for chunk in doc.noun_chunks:
            if token.i >= chunk.start and token.i < chunk.end:
                return chunk

        # Fallback to local subtree bounds without over-expanding
        left_tokens = [
            t for t in token.lefts
            if t.dep_ in {"compound", "amod", "det", "poss", "nummod"}
        ]
        start = min([t.i for t in left_tokens], default=token.i)
        return doc[start : token.i + 1]

    # ==================================================================
    # APPOSITION EXTRACTION
    # ==================================================================

    def _extract_appositions(self, doc: Doc, node_id: str) -> list[Candidate]:
        candidates: list[Candidate] = []

        for token in doc:
            if token.dep_ != "appos":
                continue

            phrase = self._clean_term_from_token(token)
            if not self._is_valid_concept_term(phrase):
                continue

            candidates.append(
                Candidate(
                    name=phrase,
                    category=ConceptCategory.CONCEPT,
                    node_id=node_id,
                    source_type=CandidateSource.APPOSITION,
                )
            )

        return candidates

    # ==================================================================
    # ENTITY EXTRACTION
    # ==================================================================

    def _extract_entities(self, doc: Doc, node_id: str) -> list[Candidate]:
        candidates: list[Candidate] = []

        for ent in doc.ents:
            category = self.RELEVANT_ENTITIES.get(ent.label_)
            if category is None:
                continue

            name = self._clean_display_name(ent.text)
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

    def _extract_noun_chunks(self, doc: Doc, node_id: str) -> list[Candidate]:
        candidates: list[Candidate] = []

        for chunk in doc.noun_chunks:
            clean_span = self._trim_chunk_span(chunk)
            if clean_span is None or len(clean_span) > self.MAX_TERM_WORDS:
                continue

            if not self._is_valid_term_structure(clean_span):
                continue

            name = self._clean_display_name(clean_span.text)
            if not self._is_valid_concept_term(name):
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

    def _extract_skills(self, doc: Doc, node_id: str) -> list[Candidate]:
        candidates: list[Candidate] = []

        for token in doc:
            skill = self._extract_skill(token)
            if skill is None:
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

    def _extract_skill(self, token: Token) -> str | None:
        if token.pos_ != "VERB" or token.lemma_.lower() in self.NON_SKILL_VERBS:
            return None

        object_token = next(
            (child for child in token.children if child.dep_ in {"obj", "dobj"}),
            None,
        )

        if object_token is not None:
            return self._build_skill_phrase(token, object_token)

        prep_phrase = self._find_prepositional_target(token)
        if prep_phrase is not None:
            return self._build_skill_phrase(token, prep_phrase)

        return None

    @staticmethod
    def _find_prepositional_target(token: Token) -> Token | None:
        for prep in token.children:
            if prep.dep_ != "prep":
                continue

            pobj = next(
                (child for child in prep.children if child.dep_ == "pobj"),
                None,
            )
            if pobj is not None:
                return prep

        return None

    def _build_skill_phrase(self, verb: Token, target: Token) -> str | None:
        tokens = [
            token for token in target.subtree
            if not token.is_punct and token.dep_ not in {"advcl", "ccomp", "xcomp", "relcl"}
        ]

        phrase = " ".join(token.text for token in tokens).strip()
        if not phrase:
            return None

        result = f"{verb.lemma_} {phrase}"
        if len(result.split()) > self.MAX_SKILL_WORDS:
            return None

        if not self._is_valid_candidate_name(result):
            return None

        return result

    # ==================================================================
    # NORMALIZATION & AGGREGATION
    # ==================================================================

    @staticmethod
    def _clean_display_name(name: str) -> str:
        name = name.strip()
        name = re.sub(r"\s+", " ", name)
        return name.strip(" \t\r\n.,;:!?()[]{}\"'")

    @classmethod
    def _canonicalize(cls, name: str) -> str:
        clean = cls._clean_display_name(name)
        return clean.casefold()

    @classmethod
    def _is_valid_candidate_name(cls, name: str) -> bool:
        clean = cls._clean_display_name(name)
        if len(clean) < 2 or len(clean.split()) > cls.MAX_TERM_WORDS:
            return False
        return any(char.isalnum() for char in clean)

    @classmethod
    def _is_valid_concept_term(cls, name: str) -> bool:
        clean = cls._clean_display_name(name)
        if not cls._is_valid_candidate_name(clean):
            return False
        return not bool(re.fullmatch(r"[\d\s.,%+\-=/]+", clean))

    def _aggregate_candidates(
        self, candidates: list[Candidate]
    ) -> dict[tuple[str, ConceptCategory], CandidateStats]:
        aggregated: dict[tuple[str, ConceptCategory], CandidateStats] = {}

        for candidate in candidates:
            name = self._clean_display_name(candidate.name)
            if not self._is_valid_candidate_name(name):
                continue

            key = (self._canonicalize(name), candidate.category)
            stats = aggregated.get(key)

            if stats is None:
                stats = CandidateStats(
                    display_name=name,
                    category=candidate.category,
                )
                aggregated[key] = stats

            stats.occurrences += 1
            stats.node_ids.add(candidate.node_id)
            stats.sources.add(candidate.source_type)

            if candidate.source_type in self.AUTHORITATIVE_SOURCES:
                stats.display_name = name

        return aggregated

    # ==================================================================
    # SCORING & FILTERING
    # ==================================================================

    def _calculate_score(self, stats: CandidateStats) -> float:
        frequency_signal = min(
            math.log1p(stats.occurrences) / self.FREQ_SCALE, 1.0
        )
        coverage_signal = min(
            math.log1p(len(stats.node_ids)) / self.COVERAGE_SCALE, 1.0
        )
        evidence_signal = self._calculate_evidence_signal(stats.sources)

        return (
            self.FREQUENCY_WEIGHT * frequency_signal
            + self.COVERAGE_WEIGHT * coverage_signal
            + self.EVIDENCE_WEIGHT * evidence_signal
        )

    def _calculate_evidence_signal(self, sources: set[CandidateSource]) -> float:
        if not sources:
            return 0.0

        best_source = max(
            self.SOURCE_WEIGHTS.get(source, 0.0) for source in sources
        )
        diversity_bonus = min(0.15 * (len(sources) - 1), 0.30)
        return min(best_source + diversity_bonus, 1.0)

    def _score_and_filter(
        self,
        aggregated: dict[tuple[str, ConceptCategory], CandidateStats],
        node_order: dict[str, int],
    ) -> list[Concept]:
        concepts: list[Concept] = []

        for stats in aggregated.values():
            sorted_nodes = sorted(
                stats.node_ids, key=lambda node_id: node_order[node_id]
            )

            if stats.sources & self.AUTHORITATIVE_SOURCES:
                concepts.append(
                    Concept(
                        name=stats.display_name,
                        category=stats.category,
                        source_node_ids=sorted_nodes,
                    )
                )
                continue

            if stats.sources == {CandidateSource.NOUN_CHUNK}:
                if stats.occurrences < 2 and len(stats.node_ids) < 2:
                    continue
                if stats.occurrences < 3 and len(stats.node_ids) < 2:
                    continue

            score = self._calculate_score(stats)
            if score < self.min_score:
                continue

            concepts.append(
                Concept(
                    name=stats.display_name,
                    category=stats.category,
                    source_node_ids=sorted_nodes,
                )
            )

        return concepts

    # ==================================================================
    # LINGUISTIC HELPERS
    # ==================================================================

    def _trim_chunk_span(self, chunk: Span) -> Span | None:
        start, end = chunk.start, chunk.end

        while start < end and chunk.doc[start].pos_ in self.BOUNDARY_POS:
            start += 1
        while end > start and chunk.doc[end - 1].pos_ in self.BOUNDARY_POS:
            end -= 1

        return chunk.doc[start:end] if start < end else None

    @classmethod
    def _is_valid_term_structure(cls, span: Span) -> bool:
        if not span:
            return False
        if not any(token.pos_ in {"NOUN", "PROPN"} for token in span):
            return False
        if span.text.replace(" ", "").isdigit():
            return False
        if span[0].pos_ in {"CCONJ", "ADP"} or span[-1].pos_ in {"CCONJ", "ADP"}:
            return False
        if span.root.lemma_.casefold() in cls.GENERIC_NOUNS:
            return False
        return True

    @staticmethod
    def _is_low_information_node(doc: Doc) -> bool:
        lexical_tokens = [
            token for token in doc if not token.is_punct and not token.is_space
        ]
        return len(lexical_tokens) <= 1