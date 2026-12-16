from __future__ import annotations

import gzip
import json
from pathlib import Path

from scripts.validate_m1a_source_atom_adjudication import (
    expand,
    expanded_csv,
    load_diagnostic,
    sha,
)

_EXPECTED_DIAGNOSTIC_SHA256 = (
    "2f7b2b00b5d79469554bb90008bb1dbb425ed117d58f2b4436199f4ae475a93a"
)


def _diagnostic_payload() -> bytes:
    diagnostic = {
        "fixtures": [
            {
                "fixture": "example.pdf",
                "source_atom_accounting": {
                    "atoms": [
                        {
                            "observation_id": "0" * 64,
                            "kind": "text_span",
                            "source_address_id": "source-example",
                            "p2_identity_key": ["source", "source-example"],
                            "evidence_location": {
                                "section": "mapper_input",
                                "path": "/pages/0/text_blocks/0/spans/0",
                            },
                            "nested_path": [],
                            "coordinate_space": "test-space",
                            "bounds": [0, 0, 1, 1],
                            "text": "x",
                        }
                    ]
                },
            }
        ]
    }
    return json.dumps(
        diagnostic,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def test_compressed_and_uncompressed_diagnostics_share_the_pinned_payload_hash(
    tmp_path: Path,
) -> None:
    diagnostic_payload = _diagnostic_payload()
    compressed_path = tmp_path / "diagnostic.json.gz"
    uncompressed_path = tmp_path / "diagnostic.json"
    compressed_path.write_bytes(gzip.compress(diagnostic_payload, mtime=0))
    uncompressed_path.write_bytes(diagnostic_payload)

    mapping = (
        b"fixture,atom_start,atom_end,disposition,outcome_id,reason\n"
        b"example.pdf,0,0,assigned_to_outcome,formula_main,source-backed\n"
    )
    mapping_path = tmp_path / "mapping.csv"
    mapping_path.write_bytes(mapping)
    summary = {
        "compact_mapping": {
            "sha256": sha(mapping),
            "size_bytes": len(mapping),
            "diagnostic_sha256": sha(compressed_path.read_bytes()),
            "diagnostic_sha256_uncompressed": _EXPECTED_DIAGNOSTIC_SHA256,
            "run_count": 1,
        }
    }

    compressed_diagnostic, compressed_raw, compressed_payload = load_diagnostic(
        compressed_path
    )
    uncompressed_diagnostic, uncompressed_raw, uncompressed_payload = load_diagnostic(
        uncompressed_path
    )

    assert compressed_diagnostic == uncompressed_diagnostic
    assert compressed_payload == uncompressed_payload == diagnostic_payload
    assert sha(compressed_payload) == sha(uncompressed_payload) == (
        _EXPECTED_DIAGNOSTIC_SHA256
    )
    assert sha(compressed_raw) == summary["compact_mapping"]["diagnostic_sha256"]
    assert sha(uncompressed_raw) == _EXPECTED_DIAGNOSTIC_SHA256

    compressed_rows = expand(
        mapping_path,
        compressed_diagnostic,
        compressed_raw,
        compressed_payload,
        summary,
    )
    uncompressed_rows = expand(
        mapping_path,
        uncompressed_diagnostic,
        uncompressed_raw,
        uncompressed_payload,
        summary,
    )

    compressed_csv = expanded_csv(compressed_rows)
    uncompressed_csv = expanded_csv(uncompressed_rows)
    assert compressed_csv == uncompressed_csv
