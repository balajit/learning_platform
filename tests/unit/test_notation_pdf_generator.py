from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pymupdf
import pytest
from pydantic import ValidationError

from scripts.generate_notation_test_pdfs import PdfSuite, generate_suite

_FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "notation_pdf_generator"
_SUITE = _FIXTURE_ROOT / "controlled_suite.json"


def test_generator_builds_controlled_mixed_content_pdf_and_manifest(tmp_path: Path) -> None:
    manifest = generate_suite(_SUITE, tmp_path)

    assert manifest.suite_id == "notation-adversarial-baseline-v1"
    assert len(manifest.cases) == len(PdfSuite.model_validate_json(_SUITE.read_text(encoding="utf-8")).cases)
    record = next(item for item in manifest.cases if item.case_id == "mixed_math_table_layout")
    assert record.page_count == 2
    assert len(record.pdf_sha256) == 64
    assert record.byte_size > 0

    pdf_path = tmp_path / record.pdf_path
    with pymupdf.open(pdf_path) as document:
        assert document.page_count == 2
        assert document[0].rotation == 0
        assert document[1].rotation == 90
        assert document[1].cropbox.width == 280
        assert document[1].cropbox.height == 200
        page_one_text = document[0].get_text("text")
        assert "A force is F = ma." in page_one_text
        assert "TABLE A" in page_one_text
        assert "cell 1" in page_one_text
        assert len(document[0].get_images(full=True)) == 1

    overflow = [
        element
        for page in record.pages
        for element in page.elements
        if element.element_id == "intentional-overflow"
    ]
    assert len(overflow) == 1
    assert overflow[0].status == "textbox_overflow"
    assert overflow[0].remaining_height is not None
    assert overflow[0].remaining_height < 0

    manifest_text = (tmp_path / "generation_manifest.json").read_text(encoding="utf-8")
    assert "expected_results" not in manifest_text
    assert "required_span_text" not in manifest_text


def test_inline_text_generator_keeps_raised_and_lowered_runs_in_one_line(
    tmp_path: Path,
) -> None:
    suite = _FIXTURE_ROOT / "m1b_sd06_controlled_suite.json"
    manifest = generate_suite(suite, tmp_path)
    record = next(
        item for item in manifest.cases
        if item.case_id == "horizontal_baseline_raised_lowered"
    )
    with pymupdf.open(tmp_path / record.pdf_path) as document:
        raw = document[0].get_text("rawdict")
        text_blocks = [
            block for block in raw["blocks"]
            if block.get("type") == 0
        ]
        lines = [
            line for block in text_blocks for line in block.get("lines", [])
        ]
        chars = [
            char
            for line in lines
            for span in line.get("spans", [])
            for char in span.get("chars", [])
        ]
        assert "".join(char["c"] for char in chars) == "abc2defi"
        assert len(lines) == 1
        assert {char["c"] for char in chars} >= {"a", "2", "i"}


def test_generator_is_byte_reproducible_for_same_input_and_runtime(tmp_path: Path) -> None:
    first = generate_suite(_SUITE, tmp_path / "first")
    second = generate_suite(_SUITE, tmp_path / "second")

    assert first.cases[0].pdf_sha256 == second.cases[0].pdf_sha256
    assert first.input_sha256 == second.input_sha256


def test_generator_refuses_to_overwrite_without_explicit_flag(tmp_path: Path) -> None:
    generate_suite(_SUITE, tmp_path)

    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        generate_suite(_SUITE, tmp_path)

    replacement = generate_suite(_SUITE, tmp_path, overwrite=True)
    assert replacement.cases[0].pdf_sha256 == hashlib.sha256(
        (tmp_path / "mixed_math_table_layout.pdf").read_bytes()
    ).hexdigest()


def test_suite_schema_rejects_unknown_fields_and_duplicate_ids() -> None:
    base = json.loads(_SUITE.read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        PdfSuite.model_validate({**base, "unexpected": True})

    duplicate = json.loads(json.dumps(base))
    duplicate["cases"].append(duplicate["cases"][0])
    with pytest.raises(ValidationError, match="unique"):
        PdfSuite.model_validate(duplicate)


def test_generator_rejects_resource_paths_escaping_suite_directory(tmp_path: Path) -> None:
    suite = {
        "schema_version": "1.0",
        "suite_id": "unsafe-resource-test",
        "cases": [{
            "case_id": "unsafe-image",
            "pages": [{
                "elements": [{
                    "kind": "image",
                    "element_id": "outside-image",
                    "path": "../outside.png",
                    "rect": [0, 0, 10, 10],
                }],
            }],
        }],
    }
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(json.dumps(suite), encoding="utf-8")

    with pytest.raises(ValueError, match="remain inside suite directory"):
        generate_suite(suite_path, tmp_path / "output")


def test_generator_rejects_non_standard_json_numeric_constants(tmp_path: Path) -> None:
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(
        '{"schema_version":"1.0","suite_id":"bad","cases":[],"bad":NaN}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="non-standard JSON"):
        generate_suite(suite_path, tmp_path / "output")


def test_suite_json_schema_exposes_discriminated_element_kinds() -> None:
    schema = PdfSuite.model_json_schema()
    page_schema = schema["$defs"]["PageSpec"]
    element_schema = page_schema["properties"]["elements"]["items"]

    assert element_schema["discriminator"]["propertyName"] == "kind"
    assert set(element_schema["discriminator"]["mapping"]) == {
        "text", "textbox", "glyphs", "inline_text", "line", "rect", "circle", "polyline", "image",
        "clip", "transparency_group", "pdf_page",
    }


def test_morph_matrix_must_not_collapse_the_linear_transform() -> None:
    base = json.loads(_SUITE.read_text(encoding="utf-8"))
    base["cases"][0]["pages"][0]["elements"][-1]["morph"]["matrix"] = [
        1, 2, 2, 4, 0, 0,
    ]
    with pytest.raises(ValidationError, match="non-zero linear determinant"):
        PdfSuite.model_validate(base)


def test_failed_suite_render_does_not_replace_existing_outputs(tmp_path: Path) -> None:
    import shutil

    output = tmp_path / "output"
    original = generate_suite(_SUITE, output)
    original_pdf = (output / original.cases[0].pdf_path).read_bytes()
    original_manifest = (output / "generation_manifest.json").read_bytes()

    suite = json.loads(_SUITE.read_text(encoding="utf-8"))
    suite["cases"].append({
        "case_id": "late-invalid-case",
        "pages": [{
            "elements": [{
                "kind": "image",
                "element_id": "outside-image",
                "path": "../outside.png",
                "rect": [0, 0, 10, 10],
            }],
        }],
    })
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(json.dumps(suite), encoding="utf-8")
    shutil.copyfile(_FIXTURE_ROOT / "pixel.png", tmp_path / "pixel.png")

    with pytest.raises(ValueError, match="remain inside suite directory"):
        generate_suite(suite_path, output, overwrite=True)

    assert (output / original.cases[0].pdf_path).read_bytes() == original_pdf
    assert (output / "generation_manifest.json").read_bytes() == original_manifest
    assert not (output / "late-invalid-case.pdf").exists()


def test_generator_suite_contains_paired_adversarial_notation_cases() -> None:
    suite = PdfSuite.model_validate_json(_SUITE.read_text(encoding="utf-8"))
    case_ids = {item.case_id for item in suite.cases}
    required = {
        "fraction_positive", "fraction_competing_bars", "underline_negative_control",
        "script_positive", "footnote_ambiguous", "inline_paragraph_equation",
        "list_item_worked_step", "table_cell_equation", "operator_precedence",
        "radical_positive", "quantity_unit", "chemistry_formula", "matrix_ambiguous",
        "centered_text_control", "display_equation", "minus_sign_negative_control",
        "nested_delimiters", "limit_expression", "vector_arrow_ambiguous",
        "checkmark_negative_control", "chemistry_charge_script",
    }
    assert required <= case_ids
    assert len(case_ids) == len(suite.cases)



def test_generator_imports_vector_pdf_page_and_preserves_extractable_text(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "equation_source.pdf"
    with pymupdf.open() as source:
        page = source.new_page(width=300, height=200)
        page.insert_text((35, 90), "Integral = ∫ f(x) dx", fontsize=18)
        page.draw_line((35, 110), (265, 110), width=1.5)
        source.save(source_path)

    suite_path = tmp_path / "suite.json"
    suite_path.write_text(json.dumps({
        "schema_version": "1.2",
        "suite_id": "vector-equation-import",
        "cases": [{
            "case_id": "latex-equation-page",
            "pages": [{
                "width": 612,
                "height": 792,
                "elements": [{
                    "kind": "pdf_page",
                    "element_id": "typeset-equation",
                    "path": "equation_source.pdf",
                    "page_index": 0,
                    "rect": [40, 180, 572, 540],
                    "crop_to_content": True,
                    "crop_margin": 10,
                }],
            }],
        }],
    }), encoding="utf-8")

    manifest = generate_suite(suite_path, tmp_path / "output")
    record = manifest.cases[0]
    with pymupdf.open(tmp_path / "output" / record.pdf_path) as generated:
        page = generated[0]
        assert "Integral" in page.get_text("text")
        assert len(page.get_drawings()) >= 1
        assert page.rect.width == 612
        assert page.rect.height == 792
        text_blocks = [
            pymupdf.Rect(block[:4])
            for block in page.get_text("blocks")
            if str(block[4]).strip()
        ]
        assert max(rect.width for rect in text_blocks) > 300


def test_generator_rejects_pdf_page_index_outside_source_document(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "equation_source.pdf"
    with pymupdf.open() as source:
        source.new_page(width=300, height=200)
        source.save(source_path)

    suite_path = tmp_path / "suite.json"
    suite_path.write_text(json.dumps({
        "schema_version": "1.2",
        "suite_id": "invalid-equation-page-index",
        "cases": [{
            "case_id": "missing-source-page",
            "pages": [{
                "elements": [{
                    "kind": "pdf_page",
                    "element_id": "missing-page",
                    "path": "equation_source.pdf",
                    "page_index": 1,
                    "rect": [40, 180, 572, 540],
                }],
            }],
        }],
    }), encoding="utf-8")

    with pytest.raises(ValueError, match="outside equation_source.pdf"):
        generate_suite(suite_path, tmp_path / "output")


def test_corrected_m0_fixtures_preserve_script_and_enclosure_geometry(tmp_path: Path) -> None:
    manifest = generate_suite(_SUITE, tmp_path)
    records = {item.case_id: item for item in manifest.cases}

    def characters(case_id: str) -> list[dict]:
        with pymupdf.open(tmp_path / records[case_id].pdf_path) as document:
            raw = document[0].get_text("rawdict")
            return [
                character
                for block in raw["blocks"] if block.get("type") == 0
                for line in block.get("lines", [])
                for span in line.get("spans", [])
                for character in span.get("chars", [])
            ]

    matrix = characters("matrix_ambiguous")
    left = next(item for item in matrix if item["c"] == "[")
    right = next(item for item in matrix if item["c"] == "]")
    row_one = [item for item in matrix if item["c"] in {"1", "0"}][:2]
    row_two = [item for item in matrix if item["c"] in {"1", "0"}][2:]
    assert left["bbox"][0] < min(item["bbox"][0] for item in row_one)
    assert right["bbox"][0] > max(item["bbox"][2] for item in row_one)
    assert left["bbox"][1] <= min(item["bbox"][1] for item in row_one)
    assert left["bbox"][3] >= max(item["bbox"][3] for item in row_two)
    assert right["bbox"][1] <= min(item["bbox"][1] for item in row_one)
    assert right["bbox"][3] >= max(item["bbox"][3] for item in row_two)

    with pymupdf.open(tmp_path / records["vector_arrow_ambiguous"].pdf_path) as document:
        page = document[0]
        vector = next(item for item in page.get_text("rawdict")["blocks"]
                      if item.get("type") == 0)
        v_char = next(
            character for line in vector["lines"]
            for span in line["spans"] for character in span["chars"]
            if character["c"] == "v"
        )
        arrow_bounds = [
            drawing["rect"] for drawing in page.get_drawings()
            if drawing["rect"].width > 0 and drawing["rect"].height > 0
        ]
        assert arrow_bounds
        arrow = min(arrow_bounds, key=lambda rect: abs(rect.width - 8))
        assert arrow.width <= 9
        assert arrow.height <= 5
        assert arrow.x0 >= v_char["bbox"][0] - 1
        assert arrow.x1 <= v_char["bbox"][2] + 1
        assert arrow.y1 < v_char["bbox"][1]

    sulfate = characters("chemistry_charge_script")
    oxygen = next(item for item in sulfate if item["c"] == "O")
    subscript_four = next(
        item for item in sulfate
        if item["c"] == "4" and item["origin"][1] > oxygen["origin"][1]
    )
    raised_charge = next(
        item for item in sulfate
        if item["c"] == "2" and item["origin"][1] < oxygen["origin"][1]
    )
    assert subscript_four["bbox"][1] > oxygen["bbox"][1]
    assert subscript_four["bbox"][0] >= oxygen["bbox"][0]
    assert 0 <= raised_charge["bbox"][0] - subscript_four["bbox"][2] <= 5

    reaction = characters("chemistry_formula")
    baseline_h = next(item for item in reaction if item["c"] == "H")
    lowered_digits = [
        item for item in reaction
        if item["c"] == "2" and item["origin"][1] > baseline_h["origin"][1]
    ]
    assert len(lowered_digits) == 3
