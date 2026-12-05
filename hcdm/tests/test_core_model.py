import unittest
from hcdm.core.model import CanonicalDocument, CanonicalNode, NodeKind
from hcdm.core.relationships import CanonicalRelationship, RelationshipKind
from hcdm.core.validation import validate_document


class ModelTests(unittest.TestCase):
    def test_recursive_tree_and_relationships(self):
        root = CanonicalNode(NodeKind.DOCUMENT)
        section = root.add(CanonicalNode(NodeKind.SECTION))
        table = section.add(CanonicalNode(NodeKind.TABLE))
        row = table.add(CanonicalNode(NodeKind.TABLE_ROW))
        row.add(CanonicalNode(NodeKind.TABLE_CELL, children=[
            CanonicalNode(NodeKind.PARAGRAPH, text="nested content")
        ]))
        doc = CanonicalDocument(root)
        self.assertEqual([], doc.validate_tree())
        nodes = list(root.walk())
        self.assertEqual(6, len(nodes))

    def test_duplicate_node_id_rejected(self):
        shared = CanonicalNode(NodeKind.PARAGRAPH)
        root = CanonicalNode(NodeKind.DOCUMENT, children=[shared, shared])
        self.assertTrue(any("duplicate node_id" in e for e in CanonicalDocument(root).validate_tree()))


if __name__ == "__main__":
    unittest.main()
