# agents/qwen_agent.py
import json
import os

from openai import AsyncOpenAI

from learning_platform.stages.concept_extractor.agents.base_extractor_agent import (
    BaseConceptExtractorAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_prompts import (
    QWEN_SYSTEM_PROMPT,
    build_extraction_user_prompt,
)
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
)


class QwenConceptAgent(BaseConceptExtractorAgent):
    """Local Qwen implementation using an OpenAI-compatible endpoint (vLLM / Ollama)."""

    def __init__(
        self,
        base_url: str | None = None,
        model_name: str | None = None,
        api_key: str = "ollama",  # Dummy key required by OpenAI client
    ) -> None:
        url = base_url or os.getenv("QWEN_BASE_URL", "http://localhost:11434/v1")
        model = model_name or os.getenv("QWEN_MODEL_NAME", "qwen2.5:14b")

        self.client = AsyncOpenAI(base_url=url, api_key=api_key)
        self.model = model

    async def extract_concepts(self, text_nodes: list[dict[str, str]]) -> ConceptExtractionResult:
        user_content = build_extraction_user_prompt(text_nodes)

        # Uses OpenAI structured outputs parsing via Pydantic schema
        response = await self.client.beta.chat.completions.parse(
            model=self.model,
            messages=[
                {"role": "system", "content": QWEN_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "ConceptExtractionResult",
                    "strict": True,
                    "schema": ConceptExtractionResult.model_json_schema(),
                },
            },
            temperature=0.0,
            max_tokens=2500,
            stop=["<|im_end|>", "<|endoftext|>"],  # Qwen stop markers
            extra_body={"thinking": {"budget_tokens": 0}},
        )

        message = response.choices[0].message

        # Fallback to reasoning_content when content is empty
        raw_payload = message.content or getattr(message, "reasoning_content", "") or ""

        if not raw_payload.strip():
            raise ValueError("Qwen local endpoint returned an empty extraction payload.")

        # Clean markdown wrappers if present
        cleaned_json = raw_payload.strip()
        if "```json" in cleaned_json:
            cleaned_json = cleaned_json.split("```json")[1].split("```")[0].strip()
        elif "```" in cleaned_json:
            cleaned_json = cleaned_json.split("```")[1].split("```")[0].strip()

        # Parse into Pydantic model
        try:
            parsed_dict = json.loads(cleaned_json)
            return ConceptExtractionResult.model_validate(parsed_dict)
        except Exception as err:
            raise ValueError(
                f"Qwen local endpoint failed to parse structured output: {err}\n"
                f"Raw payload: {raw_payload}"
            )
