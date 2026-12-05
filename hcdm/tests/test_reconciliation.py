import unittest
from hcdm.core.reconcile import (
    DispositionKind, EvidenceDisposition, validate_dispositions
)


class ReconciliationTests(unittest.TestCase):
    def test_exactly_once_valid_representation(self):
        result = validate_dispositions(
            {"e1"}, [EvidenceDisposition("e1", DispositionKind.REPRESENTED,
                                        target_node_ids=("n1",))], {"n1"}
        )
        self.assertEqual([], result.errors)
        self.assertTrue(result.certifiable)

    def test_missing_duplicate_and_foreign_are_rejected(self):
        result = validate_dispositions(
            {"e1"}, [
                EvidenceDisposition("e1", DispositionKind.UNRESOLVED),
                EvidenceDisposition("e1", DispositionKind.UNRESOLVED),
                EvidenceDisposition("foreign", DispositionKind.UNRESOLVED),
            ], set()
        )
        self.assertTrue(any("multiple dispositions" in e for e in result.errors))
        self.assertTrue(any("foreign evidence" in e for e in result.errors))

    def test_exclusion_requires_policy(self):
        result = validate_dispositions(
            {"e1"}, [EvidenceDisposition("e1", DispositionKind.EXCLUDED)], set()
        )
        self.assertTrue(any("requires policy_id" in e for e in result.errors))


if __name__ == "__main__":
    unittest.main()
