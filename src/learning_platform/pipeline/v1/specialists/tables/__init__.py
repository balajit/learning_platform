"""P4 table specialist contracts and reconstruction."""
from learning_platform.pipeline.v1.specialists.tables.claims import build_table_claims
from learning_platform.pipeline.v1.specialists.tables.composer import (
    TableComposer,
    TableCompositionInput,
    TableCompositionResult,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableCellCompleteness,
    TableCellSlot,
    TableContentAssignment,
    TableEdgeSupport,
    TableLogicalGroup,
    TablePageResult,
    TableReconciliationReport,
    TableRegionComponent,
    TableSlotDisposition,
    TableTopologyAlternative,
)
from learning_platform.pipeline.v1.specialists.tables.page_layout_adapter import (
    build_table_page_layout_references,
)
from learning_platform.pipeline.v1.specialists.tables.reconstruction import (
    TableReconstructionInput,
    TableReconstructionSpecialist,
    register_table_reconstruction_specialist,
)
from learning_platform.pipeline.v1.specialists.tables.vertical_slice import (
    TableVerticalSliceInput,
    TableVerticalSliceResult,
    run_table_vertical_slice,
)

__all__ = [
    "TableCellCompleteness",
    "build_table_page_layout_references",
    "build_table_claims",
    "TableComposer",
    "TableCompositionInput",
    "TableCompositionResult",
    "TableCellSlot",
    "TableContentAssignment",
    "TableEdgeSupport",
    "TablePageResult",
    "TableLogicalGroup",
    "TableReconstructionInput",
    "TableReconstructionSpecialist",
    "register_table_reconstruction_specialist",
    "TableRegionComponent",
    "TableReconciliationReport",
    "TableSlotDisposition",
    "TableTopologyAlternative",
    "TableVerticalSliceInput",
    "TableVerticalSliceResult",
    "run_table_vertical_slice",
]
