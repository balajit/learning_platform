from abc import ABC, abstractmethod
from typing import Any

from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
)


class BaseConceptReviewerAgent(ABC):
    @abstractmethod
    async def review_targeted_batch(
        self, concept_snippets: list[dict[str, Any]]
    ) -> ConceptExtractionResult:
        """Audits a targeted batch of concepts against provided snippets."""
        pass
