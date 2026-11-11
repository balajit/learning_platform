import json
import os
import logging
from typing import Any, Dict, List
from pydantic import ValidationError
import httpx
from openai import AsyncOpenAI

from learning_platform.stages.concept_extractor.agents.base_reveiwer_agent import (
    BaseConceptReviewerAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_prompts import REVIEWER_SYSTEM_PROMPT_v1
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
    ExtractedConcept,
)

logger = logging.getLogger(__name__)

class QwenLocalReviewerAgent(BaseConceptReviewerAgent):
    def __init__(
        self,
        base_url: str | None = None,
        model_name: str | None = None,
        api_key: str = "ollama",
    ) -> None:
        url = base_url or os.getenv("QWEN_BASE_URL", "http://localhost:11434/v1")
        self.model = model_name or os.getenv("QWEN_MODEL_NAME", "qwen2.5:14b")
        self.client = AsyncOpenAI(base_url=url, api_key=api_key)

    async def review_targeted_batch(
        self, concept_snippets: List[Dict[str, Any]]
    ) -> ConceptExtractionResult:
        if not concept_snippets:
            return ConceptExtractionResult(concepts=[])

        batch_input_str = json.dumps(concept_snippets, indent=2)

        messages = [
            {"role": "system", "content": REVIEWER_SYSTEM_PROMPT_v1},
            {
                "role": "user",
                "content": f"AUDIT THIS TARGETED BATCH:\n{batch_input_str}\n\nReturn strictly valid JSON matching the ConceptExtractionResult schema.",
            },
        ]

        try:
            # Standard completions call (avoid beta.chat.completions.parse on local engines)
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.0,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "ConceptExtractionResult",
                        "strict": True,
                        "schema": ConceptExtractionResult.model_json_schema(),
                    },
                },
                extra_body={"thinking": {"budget_tokens": 0}},
            )

            message = response.choices[0].message

            # Fallback to reasoning_content when content is empty (matching Pass 1)
            raw_payload = message.content or getattr(message, "reasoning_content", "") or ""

            if not raw_payload.strip():
                logger.warning("[Pass 2 Reviewer] Local endpoint returned empty payload. Recovering draft batch.")
                return self._fallback_extract_drafts(concept_snippets)

            # Clean markdown code fences if present
            cleaned_json = raw_payload.strip()
            if "```json" in cleaned_json:
                cleaned_json = cleaned_json.split("```json")[1].split("```")[0].strip()
            elif "```" in cleaned_json:
                cleaned_json = cleaned_json.split("```")[1].split("```")[0].strip()

            parsed_dict = json.loads(cleaned_json)
            return ConceptExtractionResult.model_validate(parsed_dict)

        except Exception as err:
            logger.warning(
                f"[Pass 2 Reviewer] Audit parsing failed ({err}). Recovering draft batch."
            )
            return self._fallback_extract_drafts(concept_snippets)

    def _fallback_extract_drafts(
        self, concept_snippets: List[Dict[str, Any]]
    ) -> ConceptExtractionResult:
        fallback_concepts = []
        for item in concept_snippets:
            try:
                fallback_concepts.append(ExtractedConcept.model_validate(item["concept"]))
            except Exception:
                continue
        return ConceptExtractionResult(concepts=fallback_concepts)