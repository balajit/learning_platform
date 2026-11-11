# factory.py
import logging
import os
from enum import Enum
from typing import Type

from learning_platform.stages.concept_extractor.agents.base_extractor_agent import BaseConceptExtractorAgent
from learning_platform.stages.concept_extractor.agents.extractor_agent_anthropic import AnthropicConceptAgent
from learning_platform.stages.concept_extractor.agents.extractor_agent_langchain import LangChainConceptAgent
from learning_platform.stages.concept_extractor.agents.extractor_agent_qwen import QwenConceptAgent


class AgentProvider(str, Enum):
    ANTHROPIC = "anthropic"
    LANGCHAIN = "langchain"
    QWEN = "qwen"


class ConceptAgentFactory:
    """Factory for dynamically instantiating concept extraction strategies."""

    _registry: dict[AgentProvider, type[BaseConceptExtractorAgent]] = {
        AgentProvider.ANTHROPIC: AnthropicConceptAgent,
        AgentProvider.LANGCHAIN: LangChainConceptAgent,
        AgentProvider.QWEN: QwenConceptAgent,
    }

    @classmethod
    def register_provider(
        cls, provider: AgentProvider, agent_cls: Type[BaseConceptExtractorAgent]
    ) -> None:
        cls._registry[provider] = agent_cls

    @classmethod
    def create_agent(cls, provider_override: str | None = None) -> BaseConceptExtractorAgent:
        provider_str = provider_override or os.getenv("CONCEPT_AGENT_PROVIDER", "qwen")

        try:
            provider = AgentProvider(provider_str.lower())
        except ValueError:
            valid_providers = [p.value for p in AgentProvider]
            raise ValueError(
                f"Invalid CONCEPT_AGENT_PROVIDER '{provider_str}'. Valid choices: {valid_providers}"
            )

        agent_class = cls._registry[provider]
        return agent_class()


# factory.py
import os
from enum import Enum
from typing import NamedTuple, Type

from learning_platform.stages.concept_extractor.agents.base_extractor_agent import (
    BaseConceptExtractorAgent,
)
from learning_platform.stages.concept_extractor.agents.base_reveiwer_agent import (
    BaseConceptReviewerAgent,
)
from learning_platform.stages.concept_extractor.agents.concept_reviewer_agent_qwen import (
    QwenLocalReviewerAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_agent_anthropic import (
    AnthropicConceptAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_agent_langchain import (
    LangChainConceptAgent,
)
from learning_platform.stages.concept_extractor.agents.extractor_agent_qwen import QwenConceptAgent

_logger : logging.Logger = logging.getLogger(__name__)
class PipelineProfile(str, Enum):
    LOCAL_QWEN = "local_qwen"       # Pass 1: Qwen Extractor | Pass 2: Qwen 14B Reviewer
    HYBRID_QWEN_HAIKU = "hybrid"    # Pass 1: Qwen Extractor | Pass 2: Claude Haiku Reviewer
    CLOUD_ANTHROPIC = "anthropic"   # Pass 1: Anthropic Extractor | Pass 2: Anthropic Reviewer


class AgentPair(NamedTuple):
    extractor_cls: type[BaseConceptExtractorAgent]
    reviewer_cls: type[BaseConceptReviewerAgent]


class ConceptPipelineFactory:
    """Factory for instantiating paired Extractor and Reviewer pipeline configurations."""

    _registry: dict[PipelineProfile, AgentPair] = {
        PipelineProfile.LOCAL_QWEN: AgentPair(
            extractor_cls=QwenConceptAgent,
            reviewer_cls=QwenLocalReviewerAgent,
        ),
        PipelineProfile.HYBRID_QWEN_HAIKU: AgentPair(
            extractor_cls=QwenConceptAgent,
            reviewer_cls=QwenLocalReviewerAgent,
        ),

        PipelineProfile.CLOUD_ANTHROPIC: AgentPair(
            extractor_cls=AnthropicConceptAgent,
            reviewer_cls=QwenLocalReviewerAgent,
        ),
    }

    @classmethod
    def register_profile(
        cls, profile: PipelineProfile, pair: AgentPair
    ) -> None:
        cls._registry[profile] = pair

    @classmethod
    def create_pipeline_agents(
        cls, profile_override: str | None = None
    ) -> tuple[BaseConceptExtractorAgent, BaseConceptReviewerAgent]:
        """Dynamically instantiates the paired Extractor and Reviewer agents."""
        profile_str = profile_override or os.getenv("CONCEPT_PIPELINE_PROFILE", "local_qwen")

        _logger.info(f"profile: {profile_str}")

        try:
            profile = PipelineProfile(profile_str.lower())
        except ValueError:
            _logger.error(f"Invalid PIPELINE_PROFILE '{profile_str}'", ValueError)
            valid_profiles = [p.value for p in PipelineProfile]
            raise ValueError(
                f"Invalid CONCEPT_PIPELINE_PROFILE '{profile_str}'. Valid choices: {valid_profiles}"
            )

        pair = cls._registry[profile]
        return pair.extractor_cls(), pair.reviewer_cls()