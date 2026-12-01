# agents/langchain_agent.py
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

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


class LangChainConceptAgent(BaseConceptExtractorAgent):
    """LangChain implementation utilizing structured output chains."""

    def __init__(
        self, model: str = "claude-3-5-sonnet-20241022", api_key: str | None = None
    ) -> None:
        llm = ChatAnthropic(model_name=model, api_key=api_key, temperature=0.0)
        self.runnable = llm.with_structured_output(ConceptExtractionResult)

        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                ("user", "{user_prompt}"),
            ]
        )

        self.chain = self.prompt_template | self.runnable

    async def extract_concepts(self, text_nodes: list[dict[str, str]]) -> ConceptExtractionResult:
        user_prompt = build_extraction_user_prompt(text_nodes)
        result = await self.chain.ainvoke({"user_prompt": user_prompt})
        return result
