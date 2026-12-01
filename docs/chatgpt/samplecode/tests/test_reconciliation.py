import unittest
from hcdm.core.reconcile import *
class ReconciliationTests(unittest.TestCase):
    def test_exactly_once(self):
        r=validate_dispositions({"e1"},[EvidenceDisposition("e1",DispositionKind.REPRESENTED,("n1",))],{"n1"})
        self.assertTrue(r.certifiable)
    def test_missing_duplicate_foreign_rejected(self):
        r=validate_dispositions({"e1"},[EvidenceDisposition("e1",DispositionKind.UNRESOLVED),EvidenceDisposition("e1",DispositionKind.UNRESOLVED),EvidenceDisposition("x",DispositionKind.UNRESOLVED)],set())
        self.assertTrue(any("multiple" in e for e in r.errors)); self.assertTrue(any("foreign evidence" in e for e in r.errors))
    def test_exclusion_requires_policy(self):
        r=validate_dispositions({"e1"},[EvidenceDisposition("e1",DispositionKind.EXCLUDED)],set())
        self.assertTrue(any("policy_id" in e for e in r.errors))
if __name__=="__main__": unittest.main()
