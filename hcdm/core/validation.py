from .model import CanonicalDocument
from .relationships import CanonicalRelationship


def validate_document(
    document: CanonicalDocument,
    relationships: list[CanonicalRelationship],
) -> list[str]:
    errors = document.validate_tree()
    nodes = {node.node_id for node in document.root.walk()}
    for rel in relationships:
        if rel.source_node_id not in nodes:
            errors.append(f"relationship source missing: {rel.source_node_id}")
        if rel.target_node_id not in nodes:
            errors.append(f"relationship target missing: {rel.target_node_id}")
        if rel.source_node_id == rel.target_node_id:
            errors.append("self relationship is not allowed")
    return errors
