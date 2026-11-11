# learning_platform/stages/concept_extractor/agents/schemas.py
from pydantic import BaseModel, Field

# Import domain model directly
from learning_platform.models.concept import ConceptCategory


class ExtractedConcept(BaseModel):
    name: str = Field(description="The canonical name of the extracted concept.")
    category: ConceptCategory = Field(
        description="The primary category of the concept (e.g., CONCEPT, VOCABULARY, RULE, "
                    "PROCESS, FORMULA, SKILL)."
    )
    source_node_ids: list[str] = Field(
        description="List of document node IDs where this concept is evidenced."
    )
    description: str | None = Field(
        default=None,
        description="A concise description of the concept if explicitly defined in the source text, otherwise None.",
    )


class ConceptExtractionResult(BaseModel):
    concepts: list[ExtractedConcept] = Field(
        description="List of extracted pedagogical concepts."
    )

class ReviewRequest(BaseModel):
    source_text: str
    candidate_concepts: list[ExtractedConcept]