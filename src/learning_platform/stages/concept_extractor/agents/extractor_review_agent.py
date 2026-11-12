# reviewer_agent.py
import json
import logging
from typing import List, Any

from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI

from learning_platform.models.concept import ConceptCategory
from learning_platform.stages.concept_extractor.agents.extractor_schemas import ExtractedConcept, ConceptExtractionResult
from learning_platform.stages.concept_extractor.agents.extractor_prompts import (
    REVIEWER_SYSTEM_PROMPT_v1,
    fence_source_text,
)

_LOG = logging.getLogger(__name__)

class ConceptReviewerAgent:
    def __init__(self,  model: str = "claude-3-5-sonnet-20241022", api_key: str | None = None,
                 ):
        """
        llm_client can be an OpenAI, Anthropic, or Ollama/vLLM client
        that supports structured output or JSON mode.
        """

        llm_client = ChatOpenAI(  temperature=0.0)
        self.client = llm_client
        
        

    async def review_concepts(
        self, source_text: str, candidate_concepts: List[ExtractedConcept]
    ) -> List[ExtractedConcept]:

        # Filter candidates
        candidates_to_review = [c for c in candidate_concepts if self.needs_review(c)]
        pass_through_concepts = [c for c in candidate_concepts if not self.needs_review(c)]

        user_prompt = f"""
{fence_source_text("SOURCE TEXT", source_text)}

CANDIDATE CONCEPTS:
{json.dumps([c.model_dump(mode='json') for c in candidates_to_review], indent=2)}
"""


        # Example using structured output invocation (e.g., Anthropic/OpenAI JSON response)
        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",  # Or your chosen reviewer model (e.g., Llama-3.1-8B / Claude Haiku)
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": REVIEWER_SYSTEM_PROMPT_v1},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
        )

        raw_json = json.loads(response.choices[0].message.content)
        parsed_payload = ConceptExtractionResult.model_validate(raw_json)
        return parsed_payload.concepts

    async def review_with_snippets(
            self, snippets: list[Any]
        ) -> List[ExtractedConcept]:


            user_prompt = f"""
{fence_source_text("CANDIDATE CONCEPTS WITH SOURCE", json.dumps([c.model_dump(mode="json") for c in snippets], indent=2))}
    """

            # Example using structured output invocation (e.g., Anthropic/OpenAI JSON response)
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",  # Or your chosen reviewer model (e.g., Llama-3.1-8B / Claude Haiku)
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": REVIEWER_SYSTEM_PROMPT_v1},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
            )

            raw_json = json.loads(response.choices[0].message.content)
            parsed_payload = ConceptExtractionResult.model_validate(raw_json)
            return parsed_payload.concepts

    
    def needs_review(self, concept: ExtractedConcept) -> bool:
        # If Pass 1 set description to None, there's no circular text to audit
        if concept.description is None and concept.category == ConceptCategory.APPLICATION:
            return False

        # Review concepts that have descriptions or need category verification
        return True

class OptimizedConceptReviewerAgent:
    def __init__(self, llm_client: AsyncOpenAI, model_name: str = "gpt-4o-mini"):
        self.client = llm_client
        self.model_name = model_name

    async def review_targeted_batch(
        self, concept_snippets: list[dict[str, Any]]
    ) -> Any:
        """Audits a targeted batch of concepts and their corresponding text snippets."""
        if not concept_snippets:
            return []

        prompt_payload = json.dumps(concept_snippets, indent=2)

        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": REVIEWER_SYSTEM_PROMPT_v1},
                    {
                        "role": "user",
                        "content": f"AUDIT THIS BATCH:\n{prompt_payload}",
                    },
                ],
                temperature=0.0,
            )

            raw_json = json.loads(response.choices[0].message.content)
            parsed = ConceptExtractionResult.model_validate(raw_json)
            return parsed.concepts
        except Exception as e:
            # Fallback: log error and return original unreviewed concepts in batch
            _LOG.warning(
                "Batch review failed (%s). Falling back to draft inputs.", e
            )
            return [ExtractedConcept.model_validate(item["concept"]) for item in concept_snippets]