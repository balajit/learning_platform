from abc import ABC, abstractmethod
from typing import Any

from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
)


class BaseConceptExtractorAgent(ABC):
    """Abstract Strategy interface for concept extraction agents."""

    @abstractmethod
    async def extract_concepts(
        self, text_nodes: list[dict[str, str]]
    ) -> ConceptExtractionResult:
        """Process document text nodes and extract structured concepts."""
        pass


