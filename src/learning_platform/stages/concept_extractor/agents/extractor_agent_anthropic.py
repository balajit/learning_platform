# agents/anthropic_agent.py
import asyncio
import json
import logging
from typing import Any

import anthropic

from learning_platform.stages.concept_extractor.agents.base_extractor_agent import (
    BaseConceptExtractorAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_prompts import (
    SYSTEM_PROMPT,
    build_extraction_user_prompt,
)
from learning_platform.stages.concept_extractor.agents.extractor_schemas import (
    ConceptExtractionResult,
)

logger = logging.getLogger(__name__)


class AnthropicConceptAgent(BaseConceptExtractorAgent):
    """Native Anthropic SDK implementation utilizing Structured Tool Calling."""

    def __init__(
        self, model: str = "claude-3-5-sonnet-20241022", api_key: str | None = None
    ) -> None:
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    def _get_tool_spec(self) -> dict[str, Any]:
        return {
            "name": "record_extracted_concepts",
            "description": "Record extracted canonical concepts from the document content.",
            "input_schema": ConceptExtractionResult.model_json_schema(),
        }

    async def extract_concepts(self, text_nodes: list[dict[str, str]]) -> ConceptExtractionResult:
        user_content = build_extraction_user_prompt(text_nodes)

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
            tools=[self._get_tool_spec()],
            tool_choice={"type": "tool", "name": "record_extracted_concepts"},
        )

        for content in response.content:
            if content.type == "tool_use" and content.name == "record_extracted_concepts":
                return ConceptExtractionResult.model_validate(content.input)

        raise RuntimeError("Anthropic SDK failed to execute requested tool output.")


class AnthropicBatchConceptProcessor:
    def __init__(self, api_key: str):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)

    async def submit_batch_job(
        self, node_batches: list[list[dict[str, Any]]], system_prompt: str
    ) -> str:
        """Submits multiple node batches as a single Anthropic Message Batch job."""

        requests = []
        for index, batch in enumerate(node_batches):
            custom_id = f"batch-node-{index}"

            requests.append(
                anthropic.types.message_create_params.Request(
                    custom_id=custom_id,
                    params=anthropic.types.MessageCreateParams(
                        model="claude-3-5-sonnet-20241022",
                        max_tokens=2048,
                        temperature=0.0,
                        system=system_prompt,
                        messages=[
                            {
                                "role": "user",
                                "content": f"Extract concepts from these nodes:\n{batch}",
                            }
                        ],
                    ),
                )
            )

        # Create the batch job
        message_batch = await self.client.beta.messages.batches.create(requests=requests)
        logger.info(
            f"[Anthropic Batch] Submitted batch ID: {message_batch.id} with status: {message_batch.processing_status}"
        )
        return message_batch.id

    async def poll_and_collect_results(self, batch_id: str, poll_interval_sec: int = 30):
        """Polls until completion, then streams batch result outputs."""

        while True:
            batch_status = await self.client.beta.messages.batches.retrieve(batch_id)
            logger.info(
                f"[Anthropic Batch] Status for {batch_id}: {batch_status.processing_status}"
            )

            if batch_status.processing_status == "ended":
                break

            await asyncio.sleep(poll_interval_sec)

        # Process results line by line (JSONL format stream)
        results = []
        async for result_item in await self.client.beta.messages.batches.results(batch_id):
            custom_id = result_item.custom_id

            if result_item.result.type == "succeeded":
                response_text = result_item.result.message.content[0].text
                results.append(
                    {"custom_id": custom_id, "status": "success", "content": response_text}
                )
            else:
                # Captures individual node errors inside the batch
                logger.error(
                    f"[Batch Error] Custom ID {custom_id} failed: {result_item.result.error}"
                )
                results.append(
                    {"custom_id": custom_id, "status": "failed", "error": result_item.result.error}
                )

        return results