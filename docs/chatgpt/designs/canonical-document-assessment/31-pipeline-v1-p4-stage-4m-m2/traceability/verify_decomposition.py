#!/usr/bin/env python3
"""Build and verify a reversible, heading-bounded decomposition of the M2 design."""

from __future__ import annotations

import argparse
import base64
import hashlib
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

SOURCE_COMMIT = "bad893a61bf0403f8d4a32fe2f1f9dd232fd98d5"
SOURCE_BLOB = "15c5390546b4da987550ebefad5287bc0eba1ed4"
SOURCE_SHA256 = "51a7a631c1b82b79f89586dab7e39ee706e5dee0c54ca6f7da0e61eb12b744e4"
EXPECTED_BRANCH = "feat/dev_canonical_model_impl_p4"
SOURCE_REL = Path(
    "docs/chatgpt/designs/canonical-document-assessment/"
    "31-pipeline-v1-p4-stage-4m-m2-GapAnalysis.md"
)
TARGET_REL = Path(
    "docs/chatgpt/designs/canonical-document-assessment/"
    "31-pipeline-v1-p4-stage-4m-m2"
)
MANIFEST_REL = Path("traceability/decomposition-manifest.json")
UTILITY_REL = Path("traceability/verify_decomposition.py")
MAX_DOCUMENT_TOKENS = 15_000
MAX_README_TOKENS = 4_000

GAP_SLUGS = {
    "G01": "reuse-existing-native-capture-evidence",
    "G02": "evidence-correlation-and-lexical-fidelity",
    "G03": "rotation-aware-pair-geometry-local-scale-and-uncertainty",
    "G04": "optional-font-metrics-are-unavailable-evidence",
    "G05": "region-admission-and-scope-in-the-existing-page-graph",
    "G06": "script-candidate-completeness-and-evidence-only-geometry",
    "G07": "reuse-drawing-observations-and-neutral-geometry-candidates",
    "G08": "recursive-containment-versus-direct-ownership",
    "G09": "accent-hypotheses-and-marker-models",
    "G10": "radical-scope-and-marker-evidence",
    "G11": "structural-and-domain-coverage",
    "G12": "joint-ambiguity-resolution-and-existing-graph",
    "G13": "recognizer-admission-excluded",
    "G14": "multimodal-fusion-excluded",
    "G15": "canonical-composition-and-orchestration",
    "G16": "qualification-infrastructure",
}
GAP_PATHS = {key: f"gaps/{key}-{slug}.md" for key, slug in GAP_SLUGS.items()}
GAP_PRIORITY = ("G03", "G05", "G07", "G09", "G10")

PART_PATHS = {
    "G03_GEOMETRY": "gaps/G03-part-01-affine-and-native-shape-evidence.md",
    "G05_REGIONS": "gaps/G05-part-01-region-hypotheses.md",
    "G06_SCRIPTS": "gaps/G06-part-01-script-grammar-and-geometry.md",
    "G08_FRACTIONS": "gaps/G08-part-01-fraction-hypothesis-enumeration.md",
    "G09_ACCENTS": "gaps/G09-part-01-accent-hypotheses.md",
    "G10_RADICALS": "gaps/G10-part-01-radical-hypotheses.md",
    "G11_AUDIT": "gaps/G11-part-01-grammar-audit-and-current-admission.md",
    "G11_MANIFEST": "gaps/G11-part-02-target-grammar-manifest.md",
    "G11_RECURSION": "gaps/G11-part-03-recursive-and-domain-coverage.md",
    "G11_ROLE_MAPS": "gaps/G11-part-04-role-maps-and-production-admission.md",
    "G12_SOLVER": "gaps/G12-part-01-joint-solver-feedback.md",
    "G15_ARTIFACT": "gaps/G15-part-01-external-artifact-boundary.md",
    "G15_COMPOSITION": "gaps/G15-part-02-canonical-composition-and-integration.md",
    "G16_EXECUTION": "gaps/G16-part-01-executable-qualification-contract.md",
    "G16_TESTS": "gaps/G16-part-02-test-migration-and-regression-ownership.md",
}

SHARED_PATHS = {
    "context": "00-shared-context.md",
    "thresholds": "shared/01-family-policy-and-thresholds.md",
    "calibration": "shared/02-calibration-and-threshold-selection.md",
    "enumeration": "shared/03-bounded-candidate-enumeration.md",
    "contracts": "shared/04-cross-section-and-model-contracts.md",
    "registries": "shared/05-structure-and-synthesis-registries.md",
    "integration": "shared/06-integration-contracts.md",
    "drawing": "shared/07-drawing-owner-scope-and-marker-evidence.md",
    "evidence": "shared/08-repository-evidence-index.md",
    "review": "reviews/01-adversarial-closure.md",
    "status": "status/01-implementation-sequence-and-readiness.md",
    "section_map": "traceability/section-mapping.md",
    "dependency_map": "traceability/gap-dependency-matrix.md",
}

DOC_TITLES = {
    SHARED_PATHS["context"]: "Shared context and source scope",
    SHARED_PATHS["thresholds"]: "Family policy and numeric threshold design",
    SHARED_PATHS["calibration"]: "Calibration, uncertainty, and policy activation",
    SHARED_PATHS["enumeration"]: "Bounded candidate enumeration",
    SHARED_PATHS["contracts"]: "Cross-section and model contracts",
    SHARED_PATHS["registries"]: "Structure and synthesis registries",
    SHARED_PATHS["integration"]: "Integration contracts and boundaries",
    SHARED_PATHS["drawing"]: "Drawing ownership and marker evidence",
    SHARED_PATHS["evidence"]: "Repository evidence index",
    SHARED_PATHS["review"]: "Existing adversarial closure content",
    SHARED_PATHS["status"]: "Implementation sequence and readiness status",
    SHARED_PATHS["section_map"]: "Original section mapping and reference hubs",
    SHARED_PATHS["dependency_map"]: "Explicit gap relationships from the source",
    PART_PATHS["G03_GEOMETRY"]: "G03 continuation — affine and native-shape evidence",
    PART_PATHS["G05_REGIONS"]: "G05 continuation — region hypotheses",
    PART_PATHS["G06_SCRIPTS"]: "G06 continuation — script grammar and geometry",
    PART_PATHS["G08_FRACTIONS"]: "G08 continuation — fraction hypotheses",
    PART_PATHS["G09_ACCENTS"]: "G09 continuation — accent hypotheses",
    PART_PATHS["G10_RADICALS"]: "G10 continuation — radical hypotheses",
    PART_PATHS["G11_AUDIT"]: "G11 part 1 — grammar audit and current admission",
    PART_PATHS["G11_MANIFEST"]: "G11 part 2 — target grammar manifest",
    PART_PATHS["G11_RECURSION"]: "G11 part 3 — recursive and domain coverage",
    PART_PATHS["G11_ROLE_MAPS"]: "G11 part 4 — role maps and production admission",
    PART_PATHS["G12_SOLVER"]: "G12 continuation — joint solver feedback",
    PART_PATHS["G15_ARTIFACT"]: "G15 part 1 — external artifact boundary",
    PART_PATHS["G15_COMPOSITION"]: "G15 part 2 — canonical composition and integration",
    PART_PATHS["G16_EXECUTION"]: "G16 continuation — executable qualification contract",
    PART_PATHS["G16_TESTS"]: "G16 continuation — test migration and regression ownership",
}

TITLE_ASSOCIATIONS = {
    "G01": ("6.5.3.6", "6.7", "6.7.1", "6.7.2", "6.7.3", "6.7.4", "6.7.6"),
    "G03": ("5.5.3", "5.5.8", "6.7.4"),
    "G05": (
        "5.6.5.1", "6.2.1.1", "6.2.1.2", "6.2.1.3", "6.2.1.4", "6.2.1.5", "6.8",
    ),
    "G06": ("5.6.3", "6.5.3.4", "6.5.3.7", "6.7.5"),
    "G07": ("5.6.4", "5.6.5", "5.6.5.1", "5.6.9", "6.5.3.6", "6.5.3.8"),
    "G08": ("5.6.7", "5.9.3", "6.5.3.8"),
    "G09": (
        "5.6.5", "5.6.5.1", "6.2.1.1", "6.2.1.2", "6.2.1.3", "6.2.1.4", "6.2.1.5",
        "6.5.3.6", "6.5.3.9",
    ),
    "G10": (
        "5.6.6", "5.6.7", "6.2.1.1", "6.2.1.2", "6.2.1.3", "6.2.1.4", "6.2.1.5",
        "6.5.3.6", "6.5.3.10", "6.7",
    ),
    "G11": (
        "6.3", "6.5.1", "6.5.2", "6.5.3.1", "6.5.3.2", "6.5.3.3", "6.5.3.4",
        "6.5.3.5", "6.5.3.6", "6.5.3.7", "6.5.3.8", "6.5.3.9", "6.5.3.10", "6.5.4",
        "6.5.5", "6.5.6", "6.6",
    ),
    "G12": ("5.6.2", "5.6.6", "5.6.7", "5.6.8", "5.11", "6.6"),
    "G15": ("5.10", "6.2.2", "6.2.3", "6.2.4", "6.6"),
    "G16": ("5.5.4", "5.5.7", "6.6", "G16.1"),
}

SECTION_ID_RE = re.compile(r"(?:G\d{2}(?:\.\d+)?|\d+(?:\.\d+)*(?:[A-Z])?)")
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
GAP_REF_RE = re.compile(r"(?<![A-Za-z0-9_])G(?:0[1-9]|1[0-6])(?:\.1)?(?![A-Za-z0-9_.])")
INLINE_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
HTML_ID_RE = re.compile(r"\bid=[\"']([^\"']+)[\"']")
SOURCE_START_RE = re.compile(
    rb'<!-- SOURCE_BLOCK_START id="(?P<id>B\d{4})" sha256="(?P<sha>[0-9a-f]{64})" -->\n'
)
SOURCE_END_PREFIX = b"<!-- SOURCE_BLOCK_END id=\""


@dataclass
class SourceBlock:
    block_id: str
    section_id: str
    heading: str
    level: int
    line_start: int
    line_end: int
    byte_start: int
    byte_end: int
    raw: bytes
    destination: str = ""
    transformations: list[dict[str, Any]] | None = None
    rendered: bytes = b""

    @property
    def anchor(self) -> str:
        return f"src-{self.block_id.lower()}"

    @property
    def sha256(self) -> str:
        return sha256(self.raw)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_text(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def jq_output(data: bytes, filter_text: str, *options: str) -> bytes:
    result = subprocess.run(
        ["jq", *options, filter_text],
        input=data,
        check=True,
        capture_output=True,
    )
    return result.stdout


def jq_lines(data: bytes, filter_text: str) -> list[str]:
    output = jq_output(data, filter_text, "-r").decode("utf-8")
    return [line for line in output.splitlines() if line]


def b64_field(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def token_counts(text: str) -> dict[str, Any]:
    try:
        import tiktoken
    except ImportError:
        estimate = math.ceil(len(text.encode("utf-8")) / 3)
        return {
            "method": "conservative UTF-8 byte length / 3 estimate",
            "cl100k_base": None,
            "o200k_base": None,
            "budget_count": estimate,
        }
    counts = {
        name: len(tiktoken.get_encoding(name).encode(text, disallowed_special=()))
        for name in ("cl100k_base", "o200k_base")
    }
    return {
        "method": "tiktoken encodings; budget count is the larger encoding count",
        **counts,
        "budget_count": max(counts.values()),
    }


def source_root() -> Path:
    return Path(__file__).resolve().parents[6]


def target_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_source(root: Path) -> bytes:
    source_path = root / SOURCE_REL
    data = source_path.read_bytes()
    if sha256(data) != SOURCE_SHA256:
        raise ValueError(
            f"source checksum mismatch for {SOURCE_REL}: {sha256(data)}"
        )
    if git_text("rev-parse", f"{SOURCE_COMMIT}:{SOURCE_REL.as_posix()}") != SOURCE_BLOB:
        raise ValueError("pinned source commit does not contain the recorded source blob")
    return data


def parse_heading_id(heading: str) -> str:
    if heading.startswith("Stage 4M / M2"):
        return "TITLE"
    if heading.startswith("Binding scope decision"):
        return "SCOPE"
    match = SECTION_ID_RE.match(heading)
    return match.group(0) if match else "UNNUMBERED-" + re.sub(r"\W+", "-", heading).strip("-")


def parse_blocks(data: bytes) -> list[SourceBlock]:
    if b"SOURCE_BLOCK_START" in data or b"SOURCE_BLOCK_END" in data:
        raise ValueError("source contains decomposition block delimiters")
    raw_lines = data.splitlines(keepends=True)
    offsets: list[int] = []
    cursor = 0
    for line in raw_lines:
        offsets.append(cursor)
        cursor += len(line)
    headings: list[tuple[int, int, str, int]] = []
    fence_char: str | None = None
    fence_len = 0
    for index, raw_line in enumerate(raw_lines):
        line = raw_line.decode("utf-8").rstrip("\r\n")
        fence = FENCE_RE.match(line)
        if fence_char is not None:
            if fence and fence.group(1)[0] == fence_char and len(fence.group(1)) >= fence_len:
                fence_char, fence_len = None, 0
            continue
        if fence:
            fence_char, fence_len = fence.group(1)[0], len(fence.group(1))
            continue
        match = HEADING_RE.match(line)
        if match:
            headings.append((index, len(match.group(1)), match.group(2).strip(), offsets[index]))
    if not headings:
        raise ValueError("source has no Markdown headings")
    starts = [(index, level, title, byte_offset) for index, level, title, byte_offset in headings]
    blocks: list[SourceBlock] = []
    if starts[0][3] > 0 and data[: starts[0][3]].strip():
        blocks.append(SourceBlock(
            block_id="B0001", section_id="PREAMBLE", heading="Unheaded source content",
            level=0, line_start=1, line_end=starts[0][0], byte_start=0,
            byte_end=starts[0][3], raw=data[: starts[0][3]],
        ))
    for index, (line_index, level, heading, start) in enumerate(starts):
        end = starts[index + 1][3] if index + 1 < len(starts) else len(data)
        end_line = starts[index + 1][0] if index + 1 < len(starts) else len(raw_lines)
        block_id = f"B{len(blocks) + 1:04d}"
        blocks.append(SourceBlock(
            block_id=block_id,
            section_id=parse_heading_id(heading),
            heading=heading,
            level=level,
            line_start=line_index + 1,
            line_end=end_line,
            byte_start=start,
            byte_end=end,
            raw=data[start:end],
        ))
    if b"".join(block.raw for block in blocks) != data:
        raise ValueError("heading-block partition does not reconstruct the source bytes")
    for block in blocks:
        block.destination = destination_for(block.section_id)
        block.transformations = []
    return blocks


def gap_entry(gap_id: str) -> str:
    slug = GAP_SLUGS.get(gap_id)
    if slug is None:
        raise ValueError(f"unknown gap identifier: {gap_id}")
    return GAP_PATHS[gap_id]


def destination_for(section_id: str) -> str:
    if section_id in {"TITLE", "SCOPE", "1", "2", "3", "4", "PREAMBLE"}:
        return SHARED_PATHS["context"]
    if section_id in GAP_PATHS:
        return GAP_PATHS[section_id]
    if section_id == "G02.1":
        return GAP_PATHS["G02"]
    if section_id == "G16.1":
        return PART_PATHS["G16_EXECUTION"]
    if section_id == "5.5.7" or section_id.startswith("5.5.7."):
        return SHARED_PATHS["calibration"]
    if section_id in {"5.5.8", "5.5.9"}:
        return SHARED_PATHS["calibration"]
    if section_id in {"5", "5.1", "5.2", "5.3", "5.4", "5.5"} or section_id.startswith(
        ("5.1.", "5.2.", "5.3.", "5.4.", "5.5.")
    ):
        return SHARED_PATHS["thresholds"]
    if section_id == "5.6" or section_id.startswith("5.6."):
        return SHARED_PATHS["enumeration"]
    if section_id in {"5.7", "5.8", "5.9"} or section_id.startswith(("5.7.", "5.8.", "5.9.")):
        if section_id.startswith("5.9.3"):
            return SHARED_PATHS["registries"]
        return SHARED_PATHS["contracts"]
    if section_id == "5.10":
        return PART_PATHS["G15_ARTIFACT"]
    if section_id == "5.11" or section_id.startswith("5.11."):
        return PART_PATHS["G12_SOLVER"]
    if section_id in {"6", "6.1", "6.2"}:
        return SHARED_PATHS["integration"]
    if section_id.startswith("6.2.1"):
        return SHARED_PATHS["drawing"]
    if section_id in {"6.2.2", "6.2.3", "6.2.4"} or section_id.startswith(("6.2.3.", "6.2.4.")):
        return PART_PATHS["G15_COMPOSITION"]
    if section_id in {"6.3", "6.4", "6.4.1", "6.5", "6.5.2", "6.5.3"}:
        return PART_PATHS["G11_AUDIT"]
    if section_id == "6.5.1":
        return PART_PATHS["G11_MANIFEST"]
    if section_id in {"6.5.3.1", "6.5.3.2", "6.5.3.3", "6.5.3.5"}:
        return PART_PATHS["G11_RECURSION"]
    if section_id in {"6.5.3.4", "6.5.3.7"}:
        return PART_PATHS["G06_SCRIPTS"]
    if section_id == "6.5.3.6":
        return SHARED_PATHS["drawing"]
    if section_id == "6.5.3.8":
        return PART_PATHS["G08_FRACTIONS"]
    if section_id == "6.5.3.9":
        return PART_PATHS["G09_ACCENTS"]
    if section_id == "6.5.3.10":
        return PART_PATHS["G10_RADICALS"]
    if section_id == "6.5.4" or section_id.startswith("6.5.4.") or section_id in {"6.5.5", "6.5.6"}:
        return PART_PATHS["G11_ROLE_MAPS"]
    if section_id == "6.6":
        return PART_PATHS["G16_TESTS"]
    if section_id == "6.7" or section_id.startswith("6.7."):
        return PART_PATHS["G03_GEOMETRY"]
    if section_id == "6.8":
        return PART_PATHS["G05_REGIONS"]
    if section_id == "7" or section_id.startswith("7."):
        return SHARED_PATHS["status"]
    if section_id in {"8", "8.1"}:
        return SHARED_PATHS["review"]
    if section_id in {"8.2", "8.3", "8.4"}:
        return SHARED_PATHS["status"]
    if section_id == "9":
        return SHARED_PATHS["evidence"]
    raise ValueError(f"no mechanical destination rule for source section {section_id!r}")


def relative_target(source_doc: str, dest_doc: str, anchor: str | None = None) -> str:
    base = PurePosixPath(source_doc).parent
    target = PurePosixPath(dest_doc)
    relative = os.path.relpath(target.as_posix(), base.as_posix())
    return relative + (f"#{anchor}" if anchor else "")


def render_link(label: str, source_doc: str, dest_doc: str, anchor: str) -> str:
    return f"[{label}]({relative_target(source_doc, dest_doc, anchor)})"


def apply_outside_code(text: str, transform: Callable[[str], tuple[str, list[dict[str, Any]]]]) -> tuple[str, list[dict[str, Any]]]:
    output: list[str] = []
    all_changes: list[dict[str, Any]] = []
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines(keepends=True):
        bare = line.rstrip("\r\n")
        fence = FENCE_RE.match(bare)
        if fence_char is not None:
            output.append(line)
            if fence and fence.group(1)[0] == fence_char and len(fence.group(1)) >= fence_len:
                fence_char, fence_len = None, 0
            continue
        if fence:
            output.append(line)
            fence_char, fence_len = fence.group(1)[0], len(fence.group(1))
            continue
        cursor = 0
        plain_start = 0
        line_out: list[str] = []
        while cursor < len(line):
            if line[cursor] != "`":
                cursor += 1
                continue
            run_end = cursor
            while run_end < len(line) and line[run_end] == "`":
                run_end += 1
            marker = line[cursor:run_end]
            close = line.find(marker, run_end)
            if close < 0:
                cursor = run_end
                continue
            changed, changes = transform(line[plain_start:cursor])
            line_out.extend((changed, line[cursor:close + len(marker)]))
            all_changes.extend(changes)
            cursor = close + len(marker)
            plain_start = cursor
        changed, changes = transform(line[plain_start:])
        line_out.append(changed)
        all_changes.extend(changes)
        output.append("".join(line_out))
    return "".join(output), all_changes


def apply_pattern(text: str, pattern: re.Pattern[str], replacement: Callable[[re.Match[str]], str], kind: str) -> tuple[str, list[dict[str, Any]]]:
    counts: Counter[tuple[str, str]] = Counter()

    def callback(match: re.Match[str]) -> str:
        before = match.group(0)
        after = replacement(match)
        if before != after:
            counts[(before, after)] += 1
        return after

    output = pattern.sub(callback, text)
    records = [
        {"kind": kind, "before": before, "after": after, "count": count}
        for (before, after), count in sorted(counts.items())
    ]
    return output, records


def gap_primary_block(blocks: list[SourceBlock], gap_id: str) -> SourceBlock:
    matches = [item for item in blocks if item.section_id == gap_id]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one primary block for {gap_id}, found {len(matches)}")
    return matches[0]


def block_index(blocks: list[SourceBlock]) -> dict[str, list[SourceBlock]]:
    result: dict[str, list[SourceBlock]] = defaultdict(list)
    for block in blocks:
        if block.section_id not in {"TITLE", "SCOPE", "PREAMBLE"} and not block.section_id.startswith("UNNUMBERED-"):
            result[block.section_id].append(block)
    return result


def parse_section_reference(text: str, start: int) -> tuple[int, str, list[tuple[str, str]], bool] | None:
    mark = re.match(r"§{1,2}\s*", text[start:])
    if not mark:
        return None
    pos = start + mark.end()
    first_match = SECTION_ID_RE.match(text, pos)
    if not first_match:
        return None
    first = first_match.group(0)
    refs: list[tuple[str, str]] = [("first", first)]
    pos = first_match.end()
    wildcard = False
    if text.startswith(".**", pos):
        pos += 3
        wildcard = True
    while not wildcard:
        saved = pos
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text) or text[pos] not in "/–-":
            pos = saved
            break
        separator = text[pos]
        pos += 1
        while pos < len(text) and text[pos].isspace():
            pos += 1
        extra_mark = re.match(r"§{1,2}\s*", text[pos:])
        if extra_mark:
            pos += extra_mark.end()
        if pos < len(text) and text[pos] == ".":
            suffix = re.match(r"\.\d+", text[pos:])
            if not suffix:
                pos = saved
                break
            raw_id = suffix.group(0)
            pos += suffix.end()
            parent = first.rsplit(".", 1)[0] if "." in first else first
            resolved_id = parent + raw_id
        else:
            full = SECTION_ID_RE.match(text, pos)
            if not full:
                pos = saved
                break
            raw_id = full.group(0)
            resolved_id = raw_id
            pos = full.end()
        refs.append((separator, resolved_id))
    return pos, mark.group(0), refs, wildcard


def resolve_reference_targets(
    parsed: tuple[int, str, list[tuple[str, str]], bool],
    sections: dict[str, list[SourceBlock]],
) -> tuple[list[SourceBlock], str, list[str]]:
    _, _, refs, wildcard = parsed
    first_id = refs[0][1]
    targets: list[SourceBlock] = []
    ids: list[str] = []
    if wildcard:
        prefix = first_id + "."
        ids = sorted(key for key in sections if key == first_id or key.startswith(prefix))
    else:
        for index, (separator, section_id) in enumerate(refs):
            if index > 0 and separator in {"–", "-"}:
                start_parts = refs[index - 1][1].split(".")
                end_parts = section_id.split(".")
                if len(start_parts) == len(end_parts) and start_parts[:-1] == end_parts[:-1]:
                    try:
                        low, high = sorted((int(start_parts[-1]), int(end_parts[-1])))
                    except ValueError:
                        ids.append(section_id)
                    else:
                        prefix = ".".join(start_parts[:-1])
                        in_range = [
                            key for key in sections
                            if key.startswith(prefix + ".")
                            and len(key.split(".")) == len(start_parts)
                            and key.split(".")[:-1] == start_parts[:-1]
                            and key.split(".")[-1].isdigit()
                            and low <= int(key.split(".")[-1]) <= high
                        ]
                        ids.extend(in_range or [refs[index - 1][1], section_id])
                else:
                    ids.extend((refs[index - 1][1], section_id))
            else:
                ids.append(section_id)
    for section_id in ids:
        targets.extend(sections.get(section_id, ()))
    unique = {item.block_id: item for item in targets}
    return [unique[key] for key in sorted(unique)], ("wildcard" if wildcard else "range/list" if len(refs) > 1 else "single"), ids


def in_external_part_context(text: str, offset: int) -> bool:
    prefix = text[max(0, offset - 40):offset]
    return bool(re.search(r"\bPart\s+\d+\s*$", prefix, re.IGNORECASE))


def transform_source_blocks(blocks: list[SourceBlock]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sections = block_index(blocks)
    block_by_gap = {gap: gap_primary_block(blocks, gap) for gap in GAP_SLUGS}
    for candidate in blocks:
        root_gap = candidate.section_id.split(".", 1)[0]
        if candidate.section_id.startswith("G") and root_gap in GAP_SLUGS:
            block_by_gap[candidate.section_id] = candidate
    hubs: dict[str, dict[str, Any]] = {}
    nonlocal_refs: list[dict[str, Any]] = []
    for block in blocks:
        text = block.raw.decode("utf-8")
        lines = text.splitlines(keepends=True)
        # The source heading is preserved verbatim; gap references in body text are linked.
        head = lines[0] if lines and HEADING_RE.match(lines[0].rstrip("\r\n")) else ""
        body = text[len(head):]
        body, gap_changes = apply_outside_code(
            body,
            lambda part: apply_pattern(
                part,
                GAP_REF_RE,
                lambda m: render_link(
                    m.group(0), block.destination,
                    block_by_gap.get(m.group(0), block_by_gap[m.group(0).split(".")[0]]).destination,
                    block_by_gap.get(m.group(0), block_by_gap[m.group(0).split(".")[0]]).anchor,
                ),
                "gap_reference",
            ),
        )

        def link_section(match: re.Match[str]) -> str:
            expression = match.group(0)
            parsed = parse_section_reference(expression, 0)
            if not parsed or parsed[0] != len(expression):
                return expression
            targets, kind, ids = resolve_reference_targets(parsed, sections)
            missing_ids = sorted({section_id for section_id in ids if not sections.get(section_id)})
            if not targets or missing_ids:
                if not in_external_part_context(body, match.start()):
                    nonlocal_refs.append({
                        "source_block_id": block.block_id,
                        "source_line": block.line_start,
                        "reference": expression,
                        "disposition": (
                            f"unresolved source section ID(s) {', '.join(missing_ids)}; preserved"
                            if missing_ids else "not_a_heading_in_this_source; preserved"
                        ),
                    })
                else:
                    nonlocal_refs.append({
                        "source_block_id": block.block_id,
                        "source_line": block.line_start,
                        "reference": expression,
                        "disposition": "external_part_reference; preserved",
                    })
                return expression
            if kind == "single" and len(targets) == 1:
                target = targets[0]
                return render_link(expression, block.destination, target.destination, target.anchor)
            hub_id = "xref-" + sha256(f"{block.block_id}\0{expression}".encode())[:16]
            duplicate_ids = sorted({section_id for section_id in ids if len(sections.get(section_id, ())) > 1})
            hub = {
                "hub_id": hub_id,
                "source_block_id": block.block_id,
                "source_line": block.line_start,
                "expression": expression,
                "reference_kind": kind,
                "section_ids": ids,
                "target_block_ids": [item.block_id for item in targets],
                "ambiguous_section_ids": duplicate_ids,
            }
            hubs[hub_id] = hub
            return render_link(
                expression, block.destination, SHARED_PATHS["section_map"], hub_id
            )

        body, section_changes = apply_outside_code(
            body,
            lambda part: apply_pattern(
                part,
                re.compile(r"§{1,2}\s*(?:G\d{2}(?:\.\d+)?|\d+(?:\.\d+)*(?:[A-Z])?)(?:\.\*\*)?(?:(?:\s*/\s*|\s*[–-]\s*)(?:§{1,2}\s*)?(?:G\d{2}(?:\.\d+)?|\d+(?:\.\d+)*(?:[A-Z])?|\.\d+))*"),
                link_section,
                "section_reference",
            ),
        )
        block.rendered = (head + body).encode("utf-8")
        block.transformations = gap_changes + section_changes
    return list(hubs.values()), nonlocal_refs


def section_anchor_link(block: SourceBlock, from_doc: str) -> str:
    label = block.section_id if block.section_id in {"TITLE", "SCOPE", "PREAMBLE"} else f"§{block.section_id}"
    return render_link(f"{label} — {block.heading}", from_doc, block.destination, block.anchor)


def title_for_path(path: str) -> str:
    if path in DOC_TITLES:
        return DOC_TITLES[path]
    for gap_id, gap_path in GAP_PATHS.items():
        if path == gap_path:
            return f"{gap_id} — {GAP_SLUGS[gap_id].replace('-', ' ')}"
    for gap_id, gap_path in GAP_PATHS.items():
        if path.startswith(gap_path[:-3] + "-part-"):
            return path.rsplit("/", 1)[-1][:-3].replace("-", " ")
    return path.rsplit("/", 1)[-1][:-3].replace("-", " ")


def block_markup(block: SourceBlock) -> bytes:
    marker = (
        f'<a id="{block.anchor}"></a>\n'
        f'<!-- SOURCE_BLOCK_START id="{block.block_id}" sha256="{block.sha256}" -->\n'
    ).encode()
    end = f'<!-- SOURCE_BLOCK_END id="{block.block_id}" -->\n'.encode()
    return marker + block.rendered + end


def source_ref_links(blocks: list[SourceBlock], gap_id: str) -> list[SourceBlock]:
    explicit = []
    pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(gap_id)}(?![A-Za-z0-9_.])")
    primary = gap_primary_block(blocks, gap_id)
    for block in blocks:
        if block.block_id == primary.block_id:
            continue
        if pattern.search(block.raw.decode("utf-8")):
            explicit.append(block)
    return explicit


def extract_code_refs(blocks: list[SourceBlock]) -> tuple[list[str], list[str]]:
    source_refs: set[str] = set()
    test_refs: set[str] = set()
    path_pattern = re.compile(r"\b(?:src|tests|scripts)/[A-Za-z0-9_./-]+")
    for block in blocks:
        text = block.raw.decode("utf-8")
        for match in path_pattern.findall(text):
            ref = match.rstrip(".,;:)")
            (test_refs if ref.startswith("tests/") else source_refs).add(ref)
    return sorted(source_refs), sorted(test_refs)


def relevant_refs(gap_id: str, blocks: list[SourceBlock], by_id: dict[str, list[SourceBlock]]) -> dict[str, list[SourceBlock]]:
    explicit = source_ref_links(blocks, gap_id)
    title = []
    for section_id in TITLE_ASSOCIATIONS.get(gap_id, ()):
        title.extend(by_id.get(section_id, ()))
    title = [item for item in title if item not in explicit and item.section_id != gap_id]
    status = by_id.get("8.3", []) + by_id.get("8.4", [])
    adversarial = [
        item for item in blocks
        if "adversarial" in item.heading.lower()
        and (item in explicit or item.section_id in {"8.1", "5.3", "5.10"})
    ]
    acceptance = [
        item for item in [gap_primary_block(blocks, gap_id), *explicit, *title]
        if re.search(r"\bacceptance\b|\brequired tests\b", item.raw.decode("utf-8"), re.IGNORECASE)
    ]
    gates = [item for item in [*explicit, *title] if item.section_id in {"8.3", "8.4"}]
    return {
        "explicit": explicit,
        "title": title,
        "status": status,
        "adversarial": adversarial,
        "acceptance": list({item.block_id: item for item in acceptance}.values()),
        "gates": list({item.block_id: item for item in gates}.values()),
    }


def explicit_dependency_records(blocks: list[SourceBlock]) -> list[dict[str, Any]]:
    by_id = block_index(blocks)
    source4 = by_id.get("4", [None])[0]
    source_g06 = by_id.get("G06", [None])[0]
    source_g07 = by_id.get("G07", [None])[0]
    source83 = by_id.get("8.3", [None])[0]
    source84 = by_id.get("8.4", [None])[0]
    source71 = by_id.get("7.1", [None])[0]
    rows = []

    def add(kind: str, gaps: list[str], block: SourceBlock | None, detail: str) -> None:
        if block is not None:
            rows.append({"kind": kind, "gaps": gaps, "source_block_id": block.block_id, "detail": detail})

    add("non-directional cross-gap contract", [f"G{i:02}" for i in range(1, 17)], source4,
        "Source §4 states the shared role allocation; this is not converted into directional edges.")
    add("uses evidence from", ["G06", "G03"], source_g06,
        "G06 explicitly says to use G03-derived quad/local-scale features.")
    add("evidence preservation reference", ["G07", "G01"], source_g07,
        "G07 explicitly states that ordered qu points are added under G01.")
    add("acceptance blocker", ["G05", "G07", "G09", "G10"], source83,
        "§8.3 explicitly says G05 blocks acceptance of drawing-derived G07/G09/G10 structures.")
    add("implementation-readiness gate", ["G05", "G07", "G09", "G10"], source84,
        "§8.4 explicitly gates end-to-end accepted notation on G05 and affected G07/G09/G10 closure.")
    add("qualification gate", ["G11"], source83,
        "§8.3 explicitly says the target admission registry is not implemented and must not be claimed in code.")
    add("qualification gate", ["G16"], source83,
        "§8.3 explicitly says held-out labels and CI execution remain blockers to qualification.")
    add("roadmap grouping; not a directional dependency", ["G16", "G01", "G02", "G03", "G04", "G05", "G06", "G07", "G11", "G08", "G09", "G10", "G12", "G15"], source71,
        "§7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.")
    return rows


def make_gap_manifest(gap_id: str, blocks: list[SourceBlock], by_id: dict[str, list[SourceBlock]], dependency_rows: list[dict[str, Any]]) -> str:
    primary = gap_primary_block(blocks, gap_id)
    refs = relevant_refs(gap_id, blocks, by_id)
    entry_path = GAP_PATHS[gap_id]

    def bullets(items: list[SourceBlock], from_doc: str) -> str:
        if not items:
            return "- None identified in the current source snapshot.\n"
        ordered = sorted({item.block_id: item for item in items}.values(), key=lambda item: item.byte_start)
        return "".join(f"- {section_anchor_link(item, from_doc)} (source lines {item.line_start}–{item.line_end}).\n" for item in ordered)

    dep_rows = [item for item in dependency_rows if gap_id in item["gaps"]]
    dep_text = (
        "".join(
            f"- **{row['kind']}** with {', '.join(other for other in row['gaps'] if other != gap_id)} — "
            f"{section_anchor_link(next(item for item in blocks if item.block_id == row['source_block_id']), entry_path)}. "
            f"{row['detail']}\n"
            for row in dep_rows
        ) or "- No explicit cross-gap dependency statement found for this gap.\n"
    )
    code_refs, test_refs = extract_code_refs([primary, *refs["explicit"], *refs["title"]])
    status_line = next((item for item in GAP_STATUSES if item["gap"] == gap_id), None)
    status = status_line["status"] if status_line else "not found in §8.3"
    shared_context = by_id["4"][0]
    shared_policy = by_id["5.1"][0]
    pieces = [
        "<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->\n",
        "## Reading manifest (generated navigation metadata)\n\n",
        f"- **Gap:** {gap_id}; existing §8.3 status: **{status}**.\n",
        f"- **Primary source section:** {section_anchor_link(primary, entry_path)} (source lines {primary.line_start}–{primary.line_end}).\n",
        "- **Required shared reading from the explicit §4 cross-gap contract:**\n",
        f"  - {section_anchor_link(shared_context, entry_path)}\n",
        f"  - {section_anchor_link(shared_policy, entry_path)} (the source states §§5.1–5.3 govern empirical decisions).\n",
        "- **Explicit source mentions (not automatically dependencies):**\n",
        bullets(refs["explicit"], entry_path),
        "- **Title-based associations (not dependency claims):**\n",
        bullets(refs["title"], entry_path),
        "- **Explicit cross-gap relationships:**\n",
        dep_text,
        "- **Existing acceptance/test sections:**\n",
        bullets(refs["acceptance"], entry_path),
        "- **Existing adversarial/review sections:**\n",
        bullets(refs["adversarial"], entry_path),
        "- **Existing status and qualification gates:**\n",
        bullets(refs["status"] + refs["gates"], entry_path),
        "- **Source code references extracted from the listed source blocks:**\n",
        ("  - Source: " + ", ".join(f"`{item}`" for item in code_refs) + "\n") if code_refs else "  - None found.\n",
        ("  - Tests: " + ", ".join(f"`{item}`" for item in test_refs) + "\n") if test_refs else "  - None found.\n",
        "\n",
    ]
    return "".join(pieces)


GAP_STATUSES: list[dict[str, str]] = []


def parse_gap_statuses(blocks: list[SourceBlock]) -> list[dict[str, str]]:
    status_block = next((item for item in blocks if item.section_id == "8.3"), None)
    if status_block is None:
        raise ValueError("source §8.3 status matrix not found")
    statuses = []
    pattern = re.compile(r"^\|\s*(G\d{2})\b.*?\|\s*\*\*(Specified|Partial|Excluded)\b", re.MULTILINE)
    for match in pattern.finditer(status_block.raw.decode("utf-8")):
        statuses.append({"gap": match.group(1), "status": match.group(2), "source_block_id": status_block.block_id})
    if {item["gap"] for item in statuses} != set(GAP_SLUGS):
        raise ValueError("§8.3 status rows do not contain exactly G01–G16")
    return statuses


def build_section_mapping(blocks: list[SourceBlock], hubs: list[dict[str, Any]], issues: list[dict[str, Any]]) -> str:
    path = SHARED_PATHS["section_map"]
    lines = [
        "<!-- GENERATED NAVIGATION METADATA: source blocks are stored once; this table contains no copied design text. -->\n",
        "# Original section mapping\n\n",
        "Each row maps one original heading/content block to its single authoritative destination. The source line range is inclusive. Generated anchors use block IDs so duplicate original section numbers remain individually addressable.\n\n",
        "| Original section | Original heading | Source lines | Destination | Destination anchor |\n",
        "|---|---|---:|---|---|\n",
    ]
    for block in blocks:
        lines.append(
            f"| `{block.section_id}` | {escape_table(block.heading)} | {block.line_start}–{block.line_end} | "
            f"[{block.destination}]({relative_target(path, block.destination, block.anchor)}) | `{block.anchor}` |\n"
        )
    lines.extend(("\n## Cross-reference hubs\n\n", "Multi-section, wildcard, or duplicate-ID references link here. The original visible reference text is preserved; each hub links to all applicable source blocks. Duplicate IDs are explicitly shown as ambiguous rather than redirected to one occurrence.\n\n"))
    for hub in sorted(hubs, key=lambda item: item["hub_id"]):
        ambiguous = hub["ambiguous_section_ids"]
        label = "Existing duplicate-ID ambiguity" if ambiguous else "Source range/list reference"
        lines.append(f'<a id="{hub["hub_id"]}"></a>\n### {label}: `{hub["expression"]}`\n\n')
        if ambiguous:
            lines.append(f"Original section identifier(s) `{', '.join(ambiguous)}` occur more than once. Both destinations are shown; no single target was selected.\n\n")
        for block_id in hub["target_block_ids"]:
            target = next(item for item in blocks if item.block_id == block_id)
            lines.append(f"- {section_anchor_link(target, path)} (source lines {target.line_start}–{target.line_end}).\n")
        lines.append("\n")
    if issues:
        lines.extend(("## Preserved references not linked to one source section\n\n", "These references were left verbatim because their target is outside this source or no unique local heading resolves them.\n\n"))
        for item in sorted(issues, key=lambda value: (value["source_line"], value["reference"])):
            block = next(value for value in blocks if value.block_id == item["source_block_id"])
            lines.append(
                f"- `{item['reference']}` at source line {item['source_line']} ({item['disposition']}); "
                f"containing section: {section_anchor_link(block, path)}.\n"
            )
    return "".join(lines)


def escape_table(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def build_dependency_matrix(blocks: list[SourceBlock], rows: list[dict[str, Any]]) -> str:
    path = SHARED_PATHS["dependency_map"]
    lines = [
        "<!-- GENERATED NAVIGATION METADATA: relationships are extracted from the source and are not new design decisions. -->\n",
        "# Explicit gap relationships and roadmap groupings\n\n",
        "This matrix distinguishes source-stated blockers/uses from shared role allocation and roadmap grouping. It does not infer dependencies from proximity or topic similarity.\n\n",
        "| Relationship type | Gap IDs | Source section | Note |\n",
        "|---|---|---|---|\n",
    ]
    for row in rows:
        block = next(item for item in blocks if item.block_id == row["source_block_id"])
        lines.append(
            f"| {row['kind']} | {', '.join(row['gaps'])} | {section_anchor_link(block, path)} | {row['detail']} |\n"
        )
    return "".join(lines)


def generated_header(path: str) -> str:
    title = title_for_path(path)
    index_link = os.path.relpath("README.md", PurePosixPath(path).parent.as_posix())
    return (
        "<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->\n"
        f"# {title}\n\n"
        f"[Master index]({index_link})\n\n"
        "Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.\n\n"
    )


def append_blocks(path: str, blocks: list[SourceBlock]) -> bytes:
    content = [generated_header(path).encode("utf-8")]
    assigned = sorted((item for item in blocks if item.destination == path), key=lambda item: item.byte_start)
    for index, block in enumerate(assigned):
        content.append(block_markup(block))
        if index < len(assigned) - 1:
            content.append(b"\n")
    return b"".join(content)


def link_for_block(from_doc: str, block: SourceBlock) -> str:
    label = f"§{block.section_id} — {block.heading}"
    return render_link(label, from_doc, block.destination, block.anchor)


def section_ids_in_doc(blocks: list[SourceBlock], path: str) -> str:
    assigned = [item for item in sorted(blocks, key=lambda item: item.byte_start) if item.destination == path]
    return "; ".join(
        f"`{item.section_id}` L{item.line_start}–{item.line_end}"
        for item in assigned
    )


def source_document_statuses(blocks: list[SourceBlock]) -> list[dict[str, str]]:
    global GAP_STATUSES
    GAP_STATUSES = parse_gap_statuses(blocks)
    return GAP_STATUSES


def render_gap_entry(gap_id: str, blocks: list[SourceBlock], by_id: dict[str, list[SourceBlock]], dependency_rows: list[dict[str, Any]]) -> bytes:
    path = GAP_PATHS[gap_id]
    primary = gap_primary_block(blocks, gap_id)
    gap_status = next(item["status"] for item in GAP_STATUSES if item["gap"] == gap_id)
    parts = [
        "<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->\n",
        f"# {gap_id} entry point\n\n",
        "[Master index](../README.md)\n\n",
        f"Existing §8.3 design status: **{gap_status}**. The unchanged status-matrix block is linked below.\n\n",
        "## Reading manifest (generated navigation metadata)\n\n",
        make_gap_manifest(gap_id, blocks, by_id, dependency_rows),
        "## Dedicated parts and shared references\n\n",
    ]
    part_paths = [
        candidate for candidate in sorted(set(item.destination for item in blocks))
        if candidate.startswith(f"gaps/{gap_id}-part-")
    ]
    if part_paths:
        for item in part_paths:
            parts.append(f"- [{item}]({PurePosixPath(item).name})\n")
    else:
        parts.append("- No additional gap-specific part file.\n")
    related = relevant_refs(gap_id, blocks, by_id)
    shared_targets = sorted({
        item.destination for item in related["explicit"] + related["title"]
        if item.destination.startswith(("shared/", "status/", "reviews/"))
    })
    # The source §4 cross-gap contract explicitly makes context and family-policy
    # sections common reading, not gap-specific dependency edges.
    shared_targets = sorted(set(shared_targets) | {SHARED_PATHS["context"], SHARED_PATHS["thresholds"]})
    parts.append("\nShared/status documents referenced by this manifest:\n\n")
    if shared_targets:
        for target in shared_targets:
            rel = os.path.relpath(PurePosixPath(target).as_posix(), PurePosixPath(path).parent.as_posix())
            parts.append(f"- [{target}]({rel})\n")
    else:
        parts.append("- None beyond the shared source-context documents.\n")
    parts.append("\n## Original source blocks\n\n")
    assigned = sorted((item for item in blocks if item.destination == path), key=lambda item: item.byte_start)
    for index, block in enumerate(assigned):
        parts.append(block_markup(block).decode("utf-8"))
        if index < len(assigned) - 1:
            parts.append("\n")
    return "".join(parts).encode("utf-8")


def render_part_doc(path: str, blocks: list[SourceBlock]) -> bytes:
    items = sorted((item for item in blocks if item.destination == path), key=lambda item: item.byte_start)
    content = [generated_header(path), "## Included original sections\n\n"]
    content.extend(f"- §{item.section_id} — {item.heading}\n" for item in items)
    content.append("\n## Original source blocks\n\n")
    for index, block in enumerate(items):
        content.append(block_markup(block).decode("utf-8"))
        if index < len(items) - 1:
            content.append("\n")
    return "".join(content).encode("utf-8")


def render_statuses(blocks: list[SourceBlock]) -> str:
    status_block = next(item for item in blocks if item.section_id == "8.3")
    return f"[Source status matrix](#{status_block.anchor})\n\n"


def render_readme(
    blocks: list[SourceBlock],
    docs: dict[str, bytes],
    token_map: dict[str, dict[str, Any]],
    manifest_count: int,
    self_count: dict[str, int],
) -> bytes:
    source_counts = token_counts((ROOT / SOURCE_REL).read_text(encoding="utf-8"))
    lines = [
        "<!-- GENERATED NAVIGATION METADATA: master index only; the original design content is in marked source blocks. -->\n",
        "# Stage 4M-M2 decomposed design set\n\n",
        f"**Immutable source:** [`{SOURCE_REL.as_posix()}`](../31-pipeline-v1-p4-stage-4m-m2-GapAnalysis.md)\n\n",
        f"**Source branch/commit:** `{EXPECTED_BRANCH}` / `{SOURCE_COMMIT}`<br>\n",
        f"**Source file SHA-256:** `{SOURCE_SHA256}`<br>\n",
        f"**Source Git blob:** `{SOURCE_BLOB}`<br>\n",
        f"**Source size:** {source_counts['cl100k_base']} cl100k / {source_counts['o200k_base']} o200k tokens; budget count `{source_counts['budget_count']}`.\n\n",
        "This decomposition is a navigation/readability layer only. Original content blocks are stored once, with reversible cross-reference formatting. The source file above remains unchanged and is the immutable baseline.\n\n",
        "## Prioritized gap entry points\n\n",
    ]
    for gap_id in GAP_PRIORITY:
        heading = gap_primary_block(blocks, gap_id).heading
        lines.append(f"- [{heading}]({GAP_PATHS[gap_id]})\n")
    lines.extend(("\n## Complete gap inventory and source status (§8.3)\n\n", "| Gap | Existing status | Entry point |\n|---|---|---|\n"))
    for item in GAP_STATUSES:
        gap_id = item["gap"]
        heading = gap_primary_block(blocks, gap_id).heading
        lines.append(f"| {gap_id} | {item['status']} | [{heading}]({GAP_PATHS[gap_id]}) |\n")
    lines.extend((
        "\n## Existing roadmap reading order\n\n",
        "The source §7.1 groups work as: Step 1 — G16; Step 2 — G01–G07 and G11; Step 3 — G08–G12; Step 4 — G15; Step 5 — display/rendering outside this M2 design. This records the source grouping, not additional dependencies.\n\n",
        "Shared documents are listed in the complete inventory below. Each gap entry point links its exact source sections, shared material, existing acceptance/test references, and explicitly stated cross-gap relationships.\n\n",
        "## Traceability and verification\n\n",
        f"- [Section mapping]({SHARED_PATHS['section_map']})\n",
        f"- [Explicit gap relationships]({SHARED_PATHS['dependency_map']})\n",
        f"- [Existing adversarial closure]({SHARED_PATHS['review']})\n",
        f"- [Readiness and closure status]({SHARED_PATHS['status']})\n",
        f"- [Machine-readable decomposition manifest]({MANIFEST_REL.as_posix()}) ({manifest_count} tokens; metadata, not a design document)\n",
        f"- Verification utility: [`{UTILITY_REL.as_posix()}`]({UTILITY_REL.as_posix()}); run `uv run python {UTILITY_REL.as_posix()} verify`.\n\n",
        "## Complete Markdown document inventory\n\n",
        "Counts use tiktoken `cl100k_base` and `o200k_base` when available; the budget count is the larger. Keep the master index near or below 4,000 and individual design pieces below 15,000 where practical. The 8,000–12,000 range is preferred, not a hard gate; shorter entry points and sections are intentional. The complete section-to-file mapping is in the linked traceability document.\n\n",
        "| Document | Tokens (cl100k / o200k; budget=max) |\n|---|---:|\n",
    ))
    for path in sorted([*docs.keys(), "README.md"]):
        if path == "README.md":
            cl = self_count["cl100k_base"]
            ob = self_count["o200k_base"]
            numeric_counts = [value for value in (cl, ob) if isinstance(value, int)]
            count = self_count.get("budget_count", max(numeric_counts, default=0))
        else:
            counts = token_map[path]
            cl, ob, count = counts.get("cl100k_base", "—"), counts.get("o200k_base", "—"), counts["budget_count"]
        lines.append(f"| [`{path}`]({path}) | {cl} / {ob} ({count}) |\n")
    result = "".join(lines).encode("utf-8")
    return result


def parse_internal_links(doc_path: str, content: bytes) -> list[tuple[str, str]]:
    text = content.decode("utf-8")
    return [(match.group(1), match.group(0)) for match in INLINE_LINK_RE.finditer(text)]


def known_anchors(content: bytes) -> set[str]:
    text = content.decode("utf-8")
    anchors = set(HTML_ID_RE.findall(text))
    return anchors


def check_links(output_files: dict[str, bytes], root: Path) -> list[str]:
    issues: list[str] = []
    all_files = set(output_files)
    for doc_path, content in output_files.items():
        if not doc_path.endswith(".md"):
            continue
        for target, raw_link in parse_internal_links(doc_path, content):
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("mailto:"):
                continue
            path_part, _, fragment = target.partition("#")
            resolved = (PurePosixPath(doc_path).parent / path_part).as_posix() if path_part else doc_path
            resolved = str(PurePosixPath(os.path.normpath(resolved)))
            if resolved in all_files:
                dest = output_files[resolved]
                if fragment and fragment not in known_anchors(dest):
                    issues.append(f"{doc_path}: missing fragment {fragment!r} in {resolved}")
            else:
                filesystem_target = (root / resolved).resolve()
                if not filesystem_target.is_file():
                    issues.append(f"{doc_path}: unresolved local link {target!r}")
                elif fragment:
                    external_text = filesystem_target.read_text(encoding="utf-8")
                    if fragment not in set(HTML_ID_RE.findall(external_text)):
                        issues.append(f"{doc_path}: fragment {fragment!r} absent from external target {resolved}")
    return issues


def build_reading_manifests(blocks: list[SourceBlock], dependencies: list[dict[str, Any]]) -> None:
    by_id = block_index(blocks)
    for gap_id, path in GAP_PATHS.items():
        # Entry pages are assembled later; this pass validates that every required source block resolves.
        gap_primary_block(blocks, gap_id)
        for section_id in TITLE_ASSOCIATIONS.get(gap_id, ()):
            if section_id not in by_id:
                raise ValueError(f"title-based reading-manifest section {section_id} for {gap_id} is absent")
        if not path:
            raise ValueError(f"missing entry point for {gap_id}")
    for row in dependencies:
        if row["source_block_id"] not in {item.block_id for item in blocks}:
            raise ValueError("dependency matrix references an unknown source block")


def render_manifest(
    blocks: list[SourceBlock],
    docs: dict[str, bytes],
    doc_counts: dict[str, dict[str, Any]],
    hubs: list[dict[str, Any]],
    reference_issues: list[dict[str, Any]],
    dependencies: list[dict[str, Any]],
    statuses: list[dict[str, str]],
    readme_counts: dict[str, int],
) -> bytes:
    source_stats = token_counts((ROOT / SOURCE_REL).read_text(encoding="utf-8"))
    rows: list[str] = []

    def field(value: Any) -> str:
        return "-" if value is None else str(value)

    for block in blocks:
        rows.append("\t".join((
            "B", block.block_id, b64_field(block.section_id), b64_field(block.heading),
            str(block.level), str(block.line_start), str(block.line_end),
            str(block.byte_start), str(block.byte_end), block.sha256,
            b64_field(block.destination), block.anchor, sha256(block.rendered),
        )))
        for transformation in block.transformations or []:
            rows.append("\t".join((
                "T", block.block_id, b64_field(transformation["kind"]),
                b64_field(transformation["before"]), b64_field(transformation["after"]),
                str(transformation["count"]),
            )))
    for path, content in sorted(docs.items()):
        if path == "README.md":
            continue
        counts = doc_counts[path]
        rows.append("\t".join((
            "D", b64_field(path), sha256(content), field(counts.get("cl100k_base")),
            field(counts.get("o200k_base")), str(counts["budget_count"]),
            b64_field(counts["method"]),
        )))
    rows.append("\t".join((
        "D", b64_field("README.md"), "-", field(readme_counts.get("cl100k_base")),
        field(readme_counts.get("o200k_base")),
        str(readme_counts.get("budget_count", max(
            (value for value in readme_counts.values() if isinstance(value, int)), default=0
        ))),
        b64_field(str(readme_counts.get("method", "same tokenizer as other Markdown documents"))),
    )))
    for status in statuses:
        rows.append("\t".join(("S", status["gap"], status["status"], status["source_block_id"])))
    for item in dependencies:
        rows.append("\t".join((
            "X", b64_field(item["kind"]), ",".join(item["gaps"]),
            item["source_block_id"], b64_field(item["detail"]),
        )))
    for hub in hubs:
        rows.append("\t".join((
            "H", hub["hub_id"], hub["source_block_id"], str(hub["source_line"]),
            b64_field(hub["expression"]), b64_field(hub["reference_kind"]),
            ",".join(hub["section_ids"]), ",".join(hub["target_block_ids"]),
            ",".join(hub["ambiguous_section_ids"]),
        )))
    for item in reference_issues:
        rows.append("\t".join((
            "R", item["source_block_id"], str(item["source_line"]),
            b64_field(item["reference"]), b64_field(item["disposition"]),
        )))
    source_path = ROOT / SOURCE_REL
    rows.append("\t".join((
        "M", b64_field(SOURCE_REL.as_posix()), b64_field(EXPECTED_BRANCH),
        SOURCE_COMMIT, SOURCE_BLOB, SOURCE_SHA256, str(len(source_path.read_bytes())),
        str(len(source_path.read_bytes().splitlines())), field(source_stats.get("cl100k_base")),
        field(source_stats.get("o200k_base")), str(source_stats["budget_count"]),
        b64_field(source_stats["method"]),
    )))
    records = ("\n".join(rows) + "\n").encode("utf-8")
    jq_filter = r'''
      def d: @base64d;
      def num_or_null: if . == "-" then null else tonumber end;
      split("\n") | map(select(length > 0) | split("\t")) |
      reduce .[] as $f (
        {
          manifest_version: 1,
          decomposition_kind: "lossless mechanical source-block decomposition",
          source: {},
          token_budget: {
            preferred_design_document_tokens: [8000, 12000],
            target_design_document_tokens: 15000,
            target_master_index_tokens: 4000,
            hard_limit: false
          },
          content_blocks_in_source_order: [],
          documents: [],
          gap_statuses_from_source_section_8_3: [],
          explicit_cross_gap_relationships: [],
          section_reference_hubs: [],
          preserved_unlinked_references: []
        };
        if $f[0] == "M" then
          .source = {
            path: ($f[1] | d), branch: ($f[2] | d), commit: $f[3],
            git_blob_oid: $f[4], sha256: $f[5], byte_length: ($f[6] | tonumber),
            line_count: ($f[7] | tonumber), immutable_original: true,
            token_counts: {
              method: ($f[11] | d), cl100k_base: ($f[8] | num_or_null),
              o200k_base: ($f[9] | num_or_null), budget_count: ($f[10] | tonumber)
            }
          } | .token_budget.tokenizer_method = (.source.token_counts.method)
        elif $f[0] == "B" then
          .content_blocks_in_source_order += [{
            id: $f[1], section_id: ($f[2] | d), original_heading: ($f[3] | d),
            level: ($f[4] | tonumber), source_line_range_inclusive: [($f[5] | tonumber), ($f[6] | tonumber)],
            source_byte_range_half_open: [($f[7] | tonumber), ($f[8] | tonumber)],
            source_sha256: $f[9], destination: ($f[10] | d), destination_anchor: $f[11],
            rendered_content_sha256: $f[12], mechanical_transformations: []
          }]
        elif $f[0] == "T" then
          .content_blocks_in_source_order |= map(
            if .id == $f[1] then .mechanical_transformations += [{
              kind: ($f[2] | d), before: ($f[3] | d), after: ($f[4] | d), count: ($f[5] | tonumber)
            }] else . end
          )
        elif $f[0] == "D" then
          .documents += [{
            path: ($f[1] | d), sha256: (if $f[2] == "-" then null else $f[2] end),
            cl100k_base: ($f[3] | num_or_null), o200k_base: ($f[4] | num_or_null),
            budget_count: ($f[5] | tonumber), method: ($f[6] | d)
          }]
        elif $f[0] == "S" then
          .gap_statuses_from_source_section_8_3 += [{gap: $f[1], status: $f[2], source_block_id: $f[3]}]
        elif $f[0] == "X" then
          .explicit_cross_gap_relationships += [{kind: ($f[1] | d), gaps: ($f[2] | split(",")), source_block_id: $f[3], detail: ($f[4] | d)}]
        elif $f[0] == "H" then
          .section_reference_hubs += [{
            hub_id: $f[1], source_block_id: $f[2], source_line: ($f[3] | tonumber),
            expression: ($f[4] | d), reference_kind: ($f[5] | d),
            section_ids: (if $f[6] == "" then [] else $f[6] | split(",") end),
            target_block_ids: (if $f[7] == "" then [] else $f[7] | split(",") end),
            ambiguous_section_ids: (if $f[8] == "" then [] else $f[8] | split(",") end)
          }]
        elif $f[0] == "R" then
          .preserved_unlinked_references += [{
            source_block_id: $f[1], source_line: ($f[2] | tonumber),
            reference: ($f[3] | d), disposition: ($f[4] | d)
          }]
        else . end
      ) + {
        verification_utility: "docs/chatgpt/designs/canonical-document-assessment/31-pipeline-v1-p4-stage-4m-m2/traceability/verify_decomposition.py",
        reconstruction: {
          algorithm: "extract marked blocks, reverse recorded text substitutions in reverse order, sort by source byte start, concatenate, compare bytes and SHA-256",
          order_preserved: true
        }
      }
    '''
    return jq_output(records, jq_filter, "-S", "-R", "-s")


def count_docs(docs: dict[str, bytes]) -> dict[str, dict[str, Any]]:
    return {path: token_counts(content.decode("utf-8")) for path, content in docs.items()}


def build_output_map(blocks: list[SourceBlock]) -> tuple[dict[str, bytes], dict[str, Any]]:
    global GAP_STATUSES
    GAP_STATUSES = parse_gap_statuses(blocks)
    dependencies = explicit_dependency_records(blocks)
    build_reading_manifests(blocks, dependencies)
    hubs, reference_issues = transform_source_blocks(blocks)
    by_id = block_index(blocks)
    docs: dict[str, bytes] = {}

    # Shared context and grouped shared sections.
    for path in set(SHARED_PATHS.values()) - {SHARED_PATHS["section_map"], SHARED_PATHS["dependency_map"], SHARED_PATHS["status"], SHARED_PATHS["review"]}:
        docs[path] = append_blocks(path, blocks)
    docs[SHARED_PATHS["review"]] = append_blocks(SHARED_PATHS["review"], blocks)
    docs[SHARED_PATHS["status"]] = append_blocks(SHARED_PATHS["status"], blocks)

    for gap_id, path in GAP_PATHS.items():
        docs[path] = render_gap_entry(gap_id, blocks, by_id, dependencies)
    for path in PART_PATHS.values():
        docs[path] = render_part_doc(path, blocks)

    docs[SHARED_PATHS["section_map"]] = build_section_mapping(blocks, hubs, reference_issues).encode("utf-8")
    docs[SHARED_PATHS["dependency_map"]] = build_dependency_matrix(blocks, dependencies).encode("utf-8")

    empty_manifest = b"{}\n"
    # Build README and manifest counts to a stable fixed point; only the two displayed count fields depend on each other.
    readme_counts = {"cl100k_base": 0, "o200k_base": 0}
    manifest_count = 0
    manifest = empty_manifest
    for _ in range(20):
        doc_counts = count_docs(docs)
        readme = render_readme(blocks, docs, doc_counts, manifest_count, readme_counts)
        new_readme_counts = token_counts(readme.decode("utf-8"))
        manifest = render_manifest(
            blocks, docs, doc_counts, hubs, reference_issues, dependencies,
            GAP_STATUSES, new_readme_counts,
        )
        new_manifest_count = token_counts(manifest.decode("utf-8"))["budget_count"]
        if new_readme_counts == readme_counts and new_manifest_count == manifest_count:
            readme_counts = new_readme_counts
            manifest_count = new_manifest_count
            break
        readme_counts = new_readme_counts
        manifest_count = new_manifest_count
    else:
        raise ValueError("README/manifest token-count fixed point did not converge")
    doc_counts = count_docs(docs)
    docs["README.md"] = render_readme(blocks, docs, doc_counts, manifest_count, readme_counts)
    manifest = render_manifest(
        blocks, docs, count_docs({key: value for key, value in docs.items() if key != "README.md"}),
        hubs, reference_issues, dependencies, GAP_STATUSES,
        readme_counts,
    )
    docs[MANIFEST_REL.as_posix()] = manifest
    metadata = {
        "hubs": hubs,
        "reference_issues": reference_issues,
        "dependencies": dependencies,
        "statuses": GAP_STATUSES,
    }
    return docs, metadata


def extract_marked_blocks(content: bytes, path: str) -> list[tuple[str, str, bytes]]:
    results: list[tuple[str, str, bytes]] = []
    position = 0
    while True:
        match = SOURCE_START_RE.search(content, position)
        if not match:
            break
        block_id = match.group("id").decode("ascii")
        expected_sha = match.group("sha").decode("ascii")
        end_marker = SOURCE_END_PREFIX + block_id.encode("ascii") + b"\" -->"
        end = content.find(end_marker, match.end())
        if end < 0:
            raise ValueError(f"{path}: missing end marker for {block_id}")
        block_data = content[match.end():end]
        results.append((block_id, expected_sha, block_data))
        position = end + len(end_marker)
    return results


def reverse_transformations(rendered: bytes, transformations: list[dict[str, Any]], block_id: str) -> bytes:
    text = rendered.decode("utf-8")
    for item in reversed(transformations):
        before, after, count = item["before"], item["after"], item["count"]
        actual = text.count(after)
        if actual < count:
            raise ValueError(f"{block_id}: cannot reverse {item['kind']} transformation {before!r}")
        text = text.replace(after, before, count)
    return text.encode("utf-8")


def verify_output_map(output_files: dict[str, bytes], root: Path, source: bytes) -> dict[str, Any]:
    manifest_data = output_files.get(MANIFEST_REL.as_posix())
    if manifest_data is None:
        raise ValueError("decomposition manifest is missing")
    jq_output(
        manifest_data,
        'select(type == "object" and .manifest_version == 1) | .manifest_version',
        "-e", "-r",
    )
    source_fields = jq_lines(
        manifest_data,
        '.source | [.sha256, (.byte_length | tostring)] | @tsv',
    )
    if len(source_fields) != 1:
        raise ValueError("manifest source record is missing or malformed")
    manifest_source_sha, manifest_source_bytes = source_fields[0].split("\t")
    if manifest_source_sha != sha256(source):
        raise ValueError("manifest source checksum differs from current source")
    if int(manifest_source_bytes) != len(source):
        raise ValueError("manifest source byte length differs from current source")
    block_lines = jq_lines(
        manifest_data,
        '.content_blocks_in_source_order[] | [.id, .section_id, .source_sha256, '
        '.rendered_content_sha256, .destination, '
        '(.source_byte_range_half_open[0] | tostring), '
        '(.source_byte_range_half_open[1] | tostring), .destination_anchor] | @tsv',
    )
    transform_lines = jq_lines(
        manifest_data,
        '.content_blocks_in_source_order[] as $block | '
        '$block.mechanical_transformations[]? | '
        '[$block.id, .kind, .before, .after, (.count | tostring)] | @tsv',
    )
    transforms: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in transform_lines:
        block_id, kind, before, after, count = row.split("\t")
        transforms[block_id].append({
            "kind": kind, "before": before, "after": after, "count": int(count),
        })
    expected_blocks: list[dict[str, Any]] = []
    for row in block_lines:
        fields = row.split("\t")
        if len(fields) != 8:
            raise ValueError("manifest source-block row is malformed")
        block_id, section_id, source_hash, rendered_hash, destination, start, end, anchor = fields
        expected_blocks.append({
            "id": block_id, "section_id": section_id, "source_sha256": source_hash,
            "rendered_content_sha256": rendered_hash, "destination": destination,
            "source_byte_range_half_open": [int(start), int(end)],
            "destination_anchor": anchor,
            "mechanical_transformations": transforms.get(block_id, []),
        })
    expected_ids = [item["id"] for item in expected_blocks]
    if len(expected_ids) != len(set(expected_ids)):
        raise ValueError("manifest contains duplicate source block IDs")
    found: dict[str, tuple[str, str, bytes]] = {}
    for path, content in output_files.items():
        if not path.endswith(".md"):
            continue
        for block_id, marker_sha, data in extract_marked_blocks(content, path):
            if block_id in found:
                raise ValueError(f"source block {block_id} is duplicated")
            found[block_id] = (path, marker_sha, data)
    if set(found) != set(expected_ids):
        missing = sorted(set(expected_ids) - set(found))
        extra = sorted(set(found) - set(expected_ids))
        raise ValueError(f"source block coverage mismatch; missing={missing}, extra={extra}")
    reconstructed: list[tuple[int, bytes]] = []
    for item in expected_blocks:
        block_id = item["id"]
        found_path, marker_sha, rendered = found[block_id]
        if found_path != item["destination"]:
            raise ValueError(f"{block_id}: destination mismatch ({found_path} != {item['destination']})")
        if marker_sha != item["source_sha256"]:
            raise ValueError(f"{block_id}: marker hash differs from manifest")
        if sha256(rendered) != item["rendered_content_sha256"]:
            raise ValueError(f"{block_id}: rendered content hash mismatch")
        original = reverse_transformations(rendered, item["mechanical_transformations"], block_id)
        if sha256(original) != item["source_sha256"]:
            raise ValueError(f"{block_id}: inverse transformations do not match source block hash")
        start, end = item["source_byte_range_half_open"]
        if sha256(source[start:end]) != item["source_sha256"]:
            raise ValueError(f"{block_id}: source byte range does not match stored block hash")
        reconstructed.append((start, original))
    reconstructed.sort(key=lambda item: item[0])
    rebuilt = b"".join(item[1] for item in reconstructed)
    if rebuilt != source:
        raise ValueError("reconstructed original is not byte-for-byte identical")

    # Verify original block ranges are contiguous and exhaustive.
    expected_offset = 0
    for item in expected_blocks:
        start, end = item["source_byte_range_half_open"]
        if start != expected_offset or end < start:
            raise ValueError(f"{item['id']}: source block ranges are not contiguous/in order")
        expected_offset = end
    if expected_offset != len(source):
        raise ValueError("source block ranges do not cover the full source file")

    link_issues = check_links(output_files, root / TARGET_REL)
    if link_issues:
        raise ValueError("internal link validation failed: " + "; ".join(link_issues[:10]))
    measured = {}
    budget_overages = []
    for path, content in output_files.items():
        if path.endswith(".md"):
            measured[path] = token_counts(content.decode("utf-8"))
            limit = MAX_README_TOKENS if path == "README.md" else MAX_DOCUMENT_TOKENS
            if measured[path]["budget_count"] > limit:
                budget_overages.append({"path": path, "budget_count": measured[path]["budget_count"], "target": limit})
    status_rows = parse_gap_statuses_from_source(source)
    manifest_status_rows = jq_lines(
        manifest_data,
        '.gap_statuses_from_source_section_8_3[] | [.gap, .status] | @tsv',
    )
    manifest_statuses = dict(row.split("\t") for row in manifest_status_rows)
    if {item["gap"]: item["status"] for item in status_rows} != manifest_statuses:
        raise ValueError("gap status snapshot differs from the original source matrix")
    for gap_id in GAP_SLUGS:
        if gap_id not in manifest_statuses:
            raise ValueError(f"gap status is missing for {gap_id}")
        if GAP_PATHS[gap_id] not in output_files:
            raise ValueError(f"gap entry point is missing for {gap_id}")
    readme_statuses = {
        match.group(1): match.group(2)
        for match in re.finditer(
            r"^\|\s*(G\d{2})\s*\|\s*(Specified|Partial|Excluded)\s*\|",
            output_files["README.md"].decode("utf-8"), re.MULTILINE,
        )
    }
    if readme_statuses != manifest_statuses:
        raise ValueError("README status table differs from the original §8.3 status matrix")
    mapping_text = output_files[SHARED_PATHS["section_map"]].decode("utf-8")
    if any(item["destination_anchor"] not in mapping_text for item in expected_blocks):
        raise ValueError("section mapping omits one or more original block anchors")
    document_rows = jq_lines(
        manifest_data,
        '.documents[] | [.path, (.sha256 // ""), (.budget_count | tostring)] | @tsv',
    )
    document_records = {}
    for row in document_rows:
        path, file_hash, count = row.split("\t")
        document_records[path] = (file_hash, int(count))
    for path, (file_hash, count) in document_records.items():
        if path not in output_files:
            raise ValueError(f"manifest document is missing from output: {path}")
        if file_hash and file_hash != sha256(output_files[path]):
            raise ValueError(f"manifest destination hash mismatch for {path}")
        if path not in measured or count != measured[path]["budget_count"]:
            raise ValueError(f"manifest token count mismatch for {path}")
    local_link_count = sum(
        1
        for path, content in output_files.items() if path.endswith(".md")
        for target, _raw in parse_internal_links(path, content)
        if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target)
    )
    section_link_count = sum(
        item["count"] for block in expected_blocks
        for item in block["mechanical_transformations"]
        if item["kind"] == "section_reference"
    )
    gap_link_count = sum(
        item["count"] for block in expected_blocks
        for item in block["mechanical_transformations"]
        if item["kind"] == "gap_reference"
    )
    nonlocal_reference_count = len(jq_lines(
        manifest_data, '.preserved_unlinked_references[] | [.reference] | @tsv'
    ))
    reference_hub_count = len(jq_lines(
        manifest_data, '.section_reference_hubs[] | [.hub_id] | @tsv'
    ))
    return {
        "source_bytes": len(source),
        "source_sha256": sha256(source),
        "source_blocks": len(expected_blocks),
        "reconstruction_byte_match": rebuilt == source,
        "block_hashes_verified": len(found),
        "internal_links_verified": True,
        "internal_links_checked": local_link_count,
        "section_references_linked": section_link_count,
        "gap_references_linked": gap_link_count,
        "reference_hubs": reference_hub_count,
        "preserved_nonlocal_references": nonlocal_reference_count,
        "document_token_counts": measured,
        "soft_budget_overages": budget_overages,
        "gap_statuses_verified": len(manifest_statuses),
    }


def parse_gap_statuses_from_source(source: bytes) -> list[dict[str, str]]:
    blocks = parse_blocks(source)
    return parse_gap_statuses(blocks)


def print_report(report: dict[str, Any]) -> None:
    print(f"source_sha256: {report['source_sha256']}")
    print(f"source_bytes: {report['source_bytes']}")
    print(f"source_blocks: {report['source_blocks']}")
    print(f"reconstruction_byte_match: {report['reconstruction_byte_match']}")
    print(f"block_hashes_verified: {report['block_hashes_verified']}")
    print(f"internal_links_verified: {report['internal_links_verified']}")
    print(f"internal_links_checked: {report['internal_links_checked']}")
    print(f"section_references_linked: {report['section_references_linked']}")
    print(f"gap_references_linked: {report['gap_references_linked']}")
    print(f"reference_hubs: {report['reference_hubs']}")
    print(f"preserved_nonlocal_references: {report['preserved_nonlocal_references']}")
    print(f"gap_statuses_verified: {report['gap_statuses_verified']}")
    for item in report["soft_budget_overages"]:
        print(f"budget_target_notice: {item['path']} {item['budget_count']}>{item['target']}")
    print("document_token_counts:")
    for path, counts in sorted(report["document_token_counts"].items()):
        print(
            f"  {path}: cl100k={counts.get('cl100k_base')} "
            f"o200k={counts.get('o200k_base')} budget={counts['budget_count']}"
        )


def build() -> None:
    global ROOT
    ROOT = source_root()
    if git_text("branch", "--show-current") != EXPECTED_BRANCH:
        raise ValueError(f"expected branch {EXPECTED_BRANCH!r}")
    source = load_source(ROOT)
    target = target_root()
    utility_path = (target / UTILITY_REL).resolve()
    blocks = parse_blocks(source)
    for expected_index, block in enumerate(blocks, start=1):
        if block.block_id != f"B{expected_index:04d}":
            raise ValueError("source block identifiers are not sequential")
    output_files, _ = build_output_map(blocks)
    report = verify_output_map(output_files, ROOT, source)
    existing_files = {
        item.relative_to(target).as_posix(): item.read_bytes()
        for item in target.rglob("*")
        if item.is_file() and item.resolve() != utility_path
    }
    unexpected = set(existing_files) - set(output_files)
    if unexpected:
        raise FileExistsError(
            "target contains non-generated files; refusing to overwrite: "
            + ", ".join(sorted(unexpected))
        )
    if existing_files:
        verify_output_map(existing_files, ROOT, source)
        if set(existing_files) != set(output_files):
            missing = sorted(set(output_files) - set(existing_files))
            raise FileExistsError(
                "existing generated set is incomplete; refusing partial rebuild: "
                + ", ".join(missing)
            )
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        for rel_path, content in output_files.items():
            dest = target / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
            written.append(dest)
        actual_files = {
            item.relative_to(target).as_posix(): item.read_bytes()
            for item in target.rglob("*") if item.is_file() and item.resolve() != utility_path
        }
        report = verify_output_map(actual_files, ROOT, source)
    except Exception:
        for item in reversed(written):
            rel_path = item.relative_to(target).as_posix()
            if rel_path in existing_files:
                item.write_bytes(existing_files[rel_path])
            else:
                item.unlink(missing_ok=True)
        for directory in sorted((p for p in target.rglob("*") if p.is_dir()), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass
        raise
    print_report(report)


def verify() -> None:
    global ROOT
    ROOT = source_root()
    if git_text("branch", "--show-current") != EXPECTED_BRANCH:
        raise ValueError(f"expected branch {EXPECTED_BRANCH!r}")
    source = load_source(ROOT)
    target = target_root()
    files = {
        item.relative_to(target).as_posix(): item.read_bytes()
        for item in target.rglob("*") if item.is_file() and item.name != Path(__file__).name
    }
    report = verify_output_map(files, ROOT, source)
    print_report(report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify"))
    args = parser.parse_args()
    try:
        build() if args.command == "build" else verify()
    except Exception as error:  # noqa: BLE001 - command-line validator reports concise failure
        print(f"decomposition {args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
