"""P4 table specialist contracts and reconstruction."""
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableCellCompleteness,
    TableCellSlot,
    TableContentAssignment,
    TableEdgeSupport,
    TablePageResult,
    TableRegionComponent,
    TableTopologyAlternative,
)
from learning_platform.pipeline.v1.specialists.tables.reconstruction import (
    TableReconstructionInput,
    TableReconstructionSpecialist,
    register_table_reconstruction_specialist,
)

__all__ = [
    "TableCellCompleteness",
    "TableCellSlot",
    "TableContentAssignment",
    "TableEdgeSupport",
    "TablePageResult",
    "TableReconstructionInput",
    "TableReconstructionSpecialist",
    "register_table_reconstruction_specialist",
    "TableRegionComponent",
    "TableTopologyAlternative",
]
