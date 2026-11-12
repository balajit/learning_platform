"""Pipeline composition root — builds the orchestrator from settings.

All concrete stage wiring lives here instead of scattered across call
sites (``api.deps``, drivers, tests duplicate it).  The flow itself is
declared in :mod:`learning_platform.pipeline.definition`; this module
only decides *which implementations* fill it.
"""

from __future__ import annotations

import logging
from typing import Any

_LOG = logging.getLogger(__name__)


def create_parser(settings: Any) -> Any:
    """Create the parser selected by ``settings.parser_backend``.

    Returns ``UrlAwareParser`` wrapping ``Parser2Adapter`` for file sources
    and the HTML parser for http(s) URLs.  Unknown backends fall back to
    ``UrlAwareParser`` with a warning.
    """
    from learning_platform.stages.parser2.url_aware_parser import UrlAwareParser

    backend = settings.parser_backend.strip().lower()
    if backend != "parser2":
        _LOG.info("Unknown parser_backend '%s'; defaulting to UrlAwareParser", backend)
    else:
        _LOG.info("Using UrlAwareParser (parser_backend='parser2')")
    return UrlAwareParser()


def build_orchestrator(
    settings: Any,
    *,
    parser: Any | None = None,
    event_bus: Any | None = None,
    plugin_registry: Any | None = None,
    retry_policy: Any | None = None,
    definition: Any | None = None,
) -> Any:
    """Build a fully-wired :class:`PipelineOrchestrator` from *settings*.

    Every dependency is injectable for tests; defaults come from settings
    (LLM-backed stages via ``from_settings`` constructors).
    """
    from learning_platform.pipeline.event_bus import SimpleEventBus
    from learning_platform.pipeline.orchestrator import PipelineOrchestrator
    from learning_platform.pipeline.plugins import PluginRegistry
    from learning_platform.stages.concept_extractor import ConceptExtractor
    from learning_platform.stages.enricher.engine import EnrichmentEngine
    from learning_platform.stages.enricher.semantic import SemanticEnricher
    from learning_platform.stages.graph_builder.graph import NetworkxGraphBuilder
    from learning_platform.stages.normalizer.structural import StructuralNormalizer
    from learning_platform.stages.sequence_builder.sequencer import TopologicalSequenceBuilder
    from learning_platform.stages.unit_builder.builder import LearningUnitBuilder

    return PipelineOrchestrator(
        parser=parser or create_parser(settings),
        normalizer=StructuralNormalizer(),
        enricher=SemanticEnricher(engine=EnrichmentEngine.from_settings(settings)),
        unit_builder=LearningUnitBuilder(),
        concept_extractor=ConceptExtractor.from_settings(settings),
        graph_builder=NetworkxGraphBuilder(),
        sequence_builder=TopologicalSequenceBuilder(),
        event_bus=event_bus or SimpleEventBus(),
        plugin_registry=plugin_registry or PluginRegistry(),
        retry_policy=retry_policy,
        definition=definition,
    )
