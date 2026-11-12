"""Declarative pipeline definition — stages as data, not hardcoded calls.

The per-document flow used to be written out twice (sync + async) as a
fixed sequence of method calls in :class:`DocumentLoop`.  Here the flow is
a :class:`PipelineDefinition`: an ordered tuple of :class:`StageSpec`
entries.  The loop executes the definition; adding, removing, or
reordering a stage means editing the definition, not the executor.

Each spec binds a stage function taking the named state inputs and
returning a single value stored under ``output``.  An optional ``post``
hook derives secondary state (e.g. flattening page annotations).
``checkpoint_keys`` declares the resume payload for stages that persist
checkpoints (used only by the async executor).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DocState:
    """Mutable per-document state threaded through the stage chain."""

    document: Any = None
    pages: list[Any] = field(default_factory=list)
    units: list[Any] = field(default_factory=list)
    annotations: list[Any] = field(default_factory=list)
    concepts: Any = None
    graph: Any = None
    study_plan: Any = None


@dataclass(frozen=True)
class StageSpec:
    """One executable stage in a pipeline definition.

    Attributes
    ----------
    name:
        Stage name used in events, telemetry, logs, and resume slices.
    run:
        Callable taking the declared ``inputs`` (in order) and returning
        the value stored under ``output``.
    inputs:
        ``DocState`` attribute names passed to ``run`` positionally.
    output:
        ``DocState`` attribute name receiving the return value.
    checkpoint_keys:
        ``DocState`` attributes included in the resume payload after this
        stage (async executor only; empty means no checkpoint).
    post:
        Optional hook ``(state) -> None`` run after storing the output
        (e.g. deriving annotations from pages).
    """

    name: str
    run: Callable[..., Any]
    inputs: tuple[str, ...] = ()
    output: str = ""
    checkpoint_keys: tuple[str, ...] = ()
    post: Callable[[DocState], None] | None = None

    def checkpoint_payload(self, state: DocState) -> dict[str, Any]:
        """Build the resume payload for this stage from *state*."""
        return {key: getattr(state, key) for key in self.checkpoint_keys}


@dataclass(frozen=True)
class PipelineDefinition:
    """An ordered, validated sequence of stage specs."""

    stages: tuple[StageSpec, ...] = ()

    def __post_init__(self) -> None:
        names = [spec.name for spec in self.stages]
        if len(set(names)) != len(names):
            raise ValueError(f"Duplicate stage names: {names}")

    def names(self) -> tuple[str, ...]:
        """Return stage names in execution order."""
        return tuple(spec.name for spec in self.stages)

    def slice_from(self, stage_name: str) -> PipelineDefinition:
        """Return the sub-definition starting at *stage_name* (inclusive)."""
        names = self.names()
        if stage_name not in names:
            raise ValueError(
                f"Unsupported start_stage '{stage_name}'. Allowed: {', '.join(names)}"
            )
        return PipelineDefinition(stages=self.stages[names.index(stage_name):])

    def select(self, *stage_names: str) -> PipelineDefinition:
        """Return a sub-definition with only *stage_names*, in definition order.

        Used for targeted reprocessing: the caller hydrates state for the
        selected stages' inputs and executes just this subset.  Unknown
        names raise ``ValueError``.
        """
        names = self.names()
        unknown = [name for name in stage_names if name not in names]
        if unknown:
            raise ValueError(
                f"Unknown stage(s) {unknown}. Available: {', '.join(names)}"
            )
        wanted = set(stage_names)
        return PipelineDefinition(
            stages=tuple(spec for spec in self.stages if spec.name in wanted)
        )

    def checkpoint_payload(self, stage_name: str, state: DocState) -> dict[str, Any]:
        """Build the resume payload for *stage_name* from *state*."""
        for spec in self.stages:
            if spec.name == stage_name:
                return spec.checkpoint_payload(state)
        raise ValueError(f"Unknown stage '{stage_name}'")


def _flatten_page_annotations(state: DocState) -> None:
    """Derive the document-level annotation list from enriched pages.

    Only overwrites when pages actually carry annotations — this preserves
    hydrated/DB annotations on runs where page content was rebuilt
    structurally without re-enrichment.
    """
    derived = [ann for page in state.pages for ann in page.annotations]
    if derived:
        state.annotations = derived


def default_definition(
    *,
    normalizer: Any,
    enricher: Any,
    unit_builder: Any,
    concept_extractor: Any,
    graph_builder: Any,
    sequence_builder: Any,
    page_grouping: Callable[..., Any] | None = None,
) -> PipelineDefinition:
    """Build the standard per-document definition from stage implementations.

    ``page_grouping`` defaults to :func:`build_page_contexts` (imported
    lazily to avoid a hard dependency at module import time).
    """
    if page_grouping is None:
        from learning_platform.models.page_context import build_page_contexts

        page_grouping = build_page_contexts
    return PipelineDefinition(
        stages=(
            StageSpec(
                name="normalizer",
                run=normalizer.normalize,
                inputs=("document",),
                output="document",
                checkpoint_keys=("document",),
            ),
            StageSpec(
                name="page_grouping",
                run=page_grouping,
                inputs=("document",),
                output="pages",
            ),
            StageSpec(
                name="enricher",
                run=enricher.enrich_pages,
                inputs=("pages",),
                output="pages",
            ),
            StageSpec(
                name="unit_builder",
                run=unit_builder.build_pages,
                inputs=("pages",),
                output="units",
            ),
            StageSpec(
                name="concept_extractor",
                run=concept_extractor.extract_pages,
                inputs=("pages", "units"),
                output="concepts",
                checkpoint_keys=("document", "units", "annotations", "concepts"),
                post=_flatten_page_annotations,
            ),
            StageSpec(
                name="graph_builder",
                run=graph_builder.build,
                inputs=("units", "concepts"),
                output="graph",
                checkpoint_keys=("document", "units", "annotations", "concepts", "graph"),
            ),
            StageSpec(
                name="sequence_builder",
                run=sequence_builder.build,
                inputs=("graph",),
                output="study_plan",
            ),
        )
    )
