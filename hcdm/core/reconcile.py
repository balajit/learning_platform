"""Exactly-once evidence disposition; deliberately refuses inferred ownership."""
from dataclasses import dataclass
from enum import Enum
from collections import Counter


class DispositionKind(str, Enum):
    REPRESENTED = "represented"
    EXCLUDED = "excluded"
    UNSUPPORTED = "unsupported"
    UNRESOLVED = "unresolved"
    EXTRACTION_FAILURE = "extraction_failure"


@dataclass(frozen=True)
class EvidenceDisposition:
    evidence_id: str
    kind: DispositionKind
    target_node_ids: tuple[str, ...] = ()
    policy_id: str | None = None
    rationale: str = ""
    supporting_evidence_ids: tuple[str, ...] = ()


@dataclass
class ReconciliationResult:
    dispositions: list[EvidenceDisposition]
    errors: list[str]

    @property
    def certifiable(self) -> bool:
        return not self.errors and all(
            d.kind in {DispositionKind.REPRESENTED, DispositionKind.EXCLUDED}
            for d in self.dispositions
        )


def validate_dispositions(
    authoritative_evidence_ids: set[str],
    dispositions: list[EvidenceDisposition],
    canonical_node_ids: set[str],
) -> ReconciliationResult:
    errors: list[str] = []
    counts = Counter(d.evidence_id for d in dispositions)

    for evidence_id in sorted(authoritative_evidence_ids):
        if counts[evidence_id] == 0:
            errors.append(f"missing disposition: {evidence_id}")
        elif counts[evidence_id] > 1:
            errors.append(f"multiple dispositions: {evidence_id}")

    for evidence_id in sorted(set(counts) - authoritative_evidence_ids):
        errors.append(f"foreign evidence assignment: {evidence_id}")

    for item in dispositions:
        for target in item.target_node_ids:
            if target not in canonical_node_ids:
                errors.append(f"foreign canonical target {target} for {item.evidence_id}")
        if item.kind is DispositionKind.EXCLUDED and not item.policy_id:
            errors.append(f"excluded evidence requires policy_id: {item.evidence_id}")
        if item.kind is DispositionKind.REPRESENTED and not item.target_node_ids:
            errors.append(f"represented evidence requires target: {item.evidence_id}")

    return ReconciliationResult(dispositions=dispositions, errors=errors)
