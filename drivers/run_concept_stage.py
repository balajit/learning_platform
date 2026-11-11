from __future__ import annotations

import argparse
import json
import logging
from typing import Any

import sys
import time
from pathlib import Path

# Setup structured logging to inspect stage execution
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
_LOG = logging.getLogger("concept_stage_driver")

from learning_platform.config import Settings
from learning_platform.models.annotation import Annotation
from learning_platform.models.document import CanonicalDocument
from learning_platform.models.learning_unit import LearningUnit
from learning_platform.stages.concept_extractor.extractor import ConceptExtractor


def load_input_json(file_path: Path, model_cls: type) -> Any:
    """Utility to load and deserialize Pydantic models from disk."""
    if not file_path.exists():
        _LOG.warning("File not found: %s. Defaulting to empty list.", file_path)
        return []
    with file_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, list):
            return [model_cls.model_validate(item) for item in data]
        return model_cls.model_validate(data)


def run_stage(doc_path: Path, ann_path: Path, units_path: Path, out_path: Path) -> None:
    """Execute the Concept Extraction stage on real data and dump diagnostic results."""
    _LOG.info("=== Starting Concept Extraction Stage Diagnostics ===")

    # 1. Load inputs
    start_time = time.monotonic()
    document: CanonicalDocument = load_input_json(doc_path, CanonicalDocument)
    annotations: list[Annotation] = load_input_json(ann_path, Annotation)
    units: list[LearningUnit] = load_input_json(units_path, LearningUnit)

    _LOG.info(
        "Inputs loaded in %.3fs | Document Nodes: %d | Annotations: %d | Units: %d",
        time.monotonic() - start_time,
        len(document.nodes),
        len(annotations),
        len(units),
    )

    # 2. Instantiate settings and extractor factory
    settings = Settings(debug=True)  # Best-effort mode to capture individual strategy errors
    extractor = ConceptExtractor.from_settings(settings)

    _LOG.info(
        "Extractor initialized with %d strategies: %s",
        len(extractor.strategies),
        [type(s).__name__ for s in extractor.strategies],
    )

    # 3. Execute stage
    stage_start = time.monotonic()
    concept_map = extractor.extract(
        document=document,
        annotations=annotations,
        units=units,
    )
    elapsed = time.monotonic() - stage_start

    # 4. Diagnostics & Reporting
    print("\n" + "=" * 60)
    print(f"STAGE EXECUTION COMPLETE (Elapsed: {elapsed:.3f}s)")
    print("=" * 60)
    print(f"Total Concepts Extracted:     {len(concept_map.concepts)}")
    print(f"Total Relationships Identified: {len(concept_map.relationships)}")
    print("-" * 60)

    # Category breakdown
    category_counts: dict[str, int] = {}
    for c in concept_map.concepts:
        cat = c.category.value if hasattr(c.category, "value") else str(c.category)
        category_counts[cat] = category_counts.get(cat, 0) + 1

    print("Concept Breakdown by Category:")
    for cat, count in sorted(category_counts.items()):
        print(f"  - {cat:<15}: {count}")

    print("-" * 60)
    print("Top 10 Extracted Concepts (by Importance Score):")
    sorted_concepts = sorted(concept_map.concepts, key=lambda x: x.importance, reverse=True)
    for c in sorted_concepts[:10]:
        print(
            f"  • [{c.category.value.upper():<10}] {c.name:<30} | "
            f"Mentions: {c.mention_count:<3} | Score: {c.importance:.3f} | Nodes: {len(c.source_node_ids)}"
        )

    print("-" * 60)
    print("Sample Relationships:")
    for r in concept_map.relationships[:5]:
        print(
            f"  • {r.source_id} --[{r.relation_type.value}]--> {r.target_id} (Weight: {r.weight})"
        )

    # 5. Export serialized output for inspection
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        f.write(concept_map.model_dump_json(indent=2))
    print(f"\n[+] Full ConceptMap dumped to: {out_path.resolve()}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Concept Extractor stage on real data.")
    parser.add_argument("--doc", type=Path, required=True, help="Path to canonical document JSON")
    parser.add_argument(
        "--ann", type=Path, default=Path("annotations.json"), help="Path to annotations JSON"
    )
    parser.add_argument(
        "--units", type=Path, default=Path("units.json"), help="Path to learning units JSON"
    )
    parser.add_argument(
        "--out", type=Path, default=Path("output/concept_map.json"), help="Path to output JSON"
    )

    args = parser.parse_args()
    run_stage(args.doc, args.ann, args.units, args.out)
