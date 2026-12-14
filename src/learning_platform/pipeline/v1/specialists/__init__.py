"""Pipeline V1 specialist execution substrate and page-local reconstructions."""

from learning_platform.pipeline.v1.specialists.contracts import (
    PageSpecialistResult,
    SourceDisposition,
    SpecialistFinding,
    SpecialistProposal,
    SpecialistStatus,
    TransformationRecord,
)
from learning_platform.pipeline.v1.specialists.footnote_reconstruction import (
    FootnoteAssociationDecision,
    FootnoteCandidate,
    FootnoteCandidateDisposition,
    FootnotePageResult,
    FootnoteReconstructionExecutionResult,
    FootnoteReconstructionInput,
    FootnoteReconstructionSpecialist,
    register_footnote_reconstruction_specialist,
)
from learning_platform.pipeline.v1.specialists.list_reconstruction import (
    ListReconstructionExecutionResult,
    ListReconstructionInput,
    ListReconstructionPageResult,
    ListReconstructionSpecialist,
    register_list_reconstruction_specialist,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageFrameEvidence,
    PageSpatialMap,
    SpatialObservation,
    build_page_spatial_map,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationScopeQualification,
    NotationRelationshipCandidate,
    NotationRelationshipGraph,
    ScriptPositionEvidence,
    build_notation_relationship_graph,
    require_global_resolution_scope,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    LayoutDisposition,
    MembershipDisposition,
    PageLayoutComponentBounds,
    PageLayoutMap,
    PageLayoutObservationAccounting,
    PageLayoutRegionCandidate,
    PageLayoutReview,
    PageLayoutScopeEvidence,
    PageLayoutSpatialRelationship,
    ReviewedPageColumn,
    ReviewedPageRegion,
    apply_page_layout_review,
    build_page_layout_map,
    qualify_page_layout_scope,
)
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistProbe,
    SpecialistRegistry,
    SpecialistRunner,
)
from learning_platform.pipeline.v1.specialists.tables import (
    TableCellCompleteness,
    TableCellSlot,
    TableComposer,
    TableCompositionInput,
    TableCompositionResult,
    TableContentAssignment,
    TableEdgeSupport,
    TableLogicalGroup,
    TablePageResult,
    TableReconciliationReport,
    TableReconstructionInput,
    TableReconstructionSpecialist,
    TableRegionComponent,
    TableSlotDisposition,
    TableTopologyAlternative,
    TableVerticalSliceInput,
    TableVerticalSliceResult,
    build_table_claims,
    register_table_reconstruction_specialist,
    run_table_vertical_slice,
)
from learning_platform.pipeline.v1.specialists.text_flow import (
    TextFlowExecutionResult,
    TextFlowInput,
    TextFlowPageResult,
    TextFlowSpecialist,
    register_text_flow_specialist,
)

__all__ = [
    "PageSpecialistResult",
    "SourceDisposition",
    "SpecialistDescriptor",
    "SpecialistFinding",
    "SpecialistProbe",
    "SpecialistProposal",
    "SpecialistRegistry",
    "SpecialistRunner",
    "SpecialistStatus",
    "TransformationRecord",
]

__all__ += [
    "TextFlowExecutionResult",
    "TextFlowInput",
    "TextFlowPageResult",
    "TextFlowSpecialist",
    "register_text_flow_specialist",
]

__all__ += [
    "FootnoteAssociationDecision",
    "FootnoteCandidate",
    "FootnoteCandidateDisposition",
    "FootnotePageResult",
    "FootnoteReconstructionExecutionResult",
    "FootnoteReconstructionInput",
    "FootnoteReconstructionSpecialist",
    "register_footnote_reconstruction_specialist",
]

__all__ += [
    "ListReconstructionExecutionResult",
    "ListReconstructionInput",
    "ListReconstructionPageResult",
    "ListReconstructionSpecialist",
    "register_list_reconstruction_specialist",
]


__all__ += [
    "TableCellCompleteness",
    "TableEdgeSupport",
    "TableRegionComponent",
    "TableComposer",
    "TableCompositionInput",
    "TableCompositionResult",
    "build_table_claims",
    "TableCellSlot",
    "TableContentAssignment",
    "TableLogicalGroup",
    "TablePageResult",
    "TableReconciliationReport",
    "TableReconstructionInput",
    "TableReconstructionSpecialist",
    "TableSlotDisposition",
    "TableTopologyAlternative",
    "TableVerticalSliceInput",
    "TableVerticalSliceResult",
    "run_table_vertical_slice",
    "register_table_reconstruction_specialist",
]


__all__ += [
    "NotationObservationLocator",
    "PageFrameEvidence",
    "PageSpatialMap",
    "SpatialObservation",
    "build_page_spatial_map",
]

__all__ += [
    "NotationOwnerReference",
    "NotationScopeQualification",
    "NotationRelationshipCandidate",
    "NotationRelationshipGraph",
    "ScriptPositionEvidence",
    "build_notation_relationship_graph",
    "require_global_resolution_scope",
]

__all__ += [
    "LayoutDisposition",
    "MembershipDisposition",
    "PageLayoutComponentBounds",
    "PageLayoutMap",
    "PageLayoutObservationAccounting",
    "PageLayoutRegionCandidate",
    "PageLayoutReview",
    "PageLayoutScopeEvidence",
    "PageLayoutSpatialRelationship",
    "ReviewedPageColumn",
    "ReviewedPageRegion",
    "apply_page_layout_review",
    "build_page_layout_map",
    "qualify_page_layout_scope",
]
