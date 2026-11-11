# ruff: noqa: E501
"""Scrape a web page into a CanonicalDocument via Docling HTML mapping.

Phase 2 entry point: this module bypasses the PDF translation by feeding
the rendered HTML straight into Docling and mapping its AST onto the
canonical ``DocumentNode`` model.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import logging
import uuid
from pathlib import Path
from typing import Any, Optional, List
from urllib.parse import urljoin, urlparse

from docling.datamodel.backend_options import HTMLBackendOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PaginatedPipelineOptions
from docling.document_converter import DocumentConverter, HTMLFormatOption
from docling_core.types.doc import (
    CodeItem,
    GroupItem,
    TableItem,
    TextItem,
    PictureItem, TableCell,
)

from playwright_stealth import Stealth
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from learning_platform.models.document import DocumentEnvelope, HorizontalAlignment, VerticalAlignment, CellStyle
# Import your Canonical Document Schema
from learning_platform.models.document import (
    CanonicalDocument,
    CodeBlock,
    DocumentMetadata,
    DocumentNode,
    Heading,
    HeadingLevel,
    Paragraph,
    SourceLocation,
    StyledText,
    TableBlock,
    CanTableCell,
    TableRow,
    TableOfContents,
    TableOfContentsEntry,
    TableOfContentsType,
    TextRun,
    InlineStyle,
    FontInfo,
    NoteType,
    Note,
    ContentBlock,
    ListItem,
    ListStyle,
    ListBlock,
    Figure,
    Link,
)
from learning_platform.stages.html_parser import ScraperConfig
from learning_platform.stages.html_parser.document_partition import DocumentTreePartitioner
from learning_platform.stages.html_parser.extractor import PageExtractor
from learning_platform.stages.html_parser.partitioning_strategy import PartitionConfig
import logging
from urllib.parse import urlparse
from playwright.async_api import Page, async_playwright, TimeoutError as PlaywrightTimeoutError
from camoufox.async_api import AsyncCamoufox

_LOG = logging.getLogger(__name__)

OUTPUT_DIR = Path("created_pdfs")
TREE_CACHE_FILE = OUTPUT_DIR / "universal_navigation_tree.json"
IMAGE_RESOLUTION_SCALE = 2.0
html_pipeline_options = PaginatedPipelineOptions()
html_pipeline_options.generate_page_images = True
html_pipeline_options.images_scale = IMAGE_RESOLUTION_SCALE

# Backend options: without ``fetch_images`` Docling emits placeholder
# PictureItems with no image data at all, which silently produces empty
# Figure nodes and zero rows in lp_document_images.
html_backend_options = HTMLBackendOptions(
    fetch_images=True,
    enable_remote_fetch=True,
)


# Global Docling converter instance configured for HTML
_DOCLING_CONVERTER = DocumentConverter(
    allowed_formats=[InputFormat.HTML],
    format_options={
        InputFormat.HTML: HTMLFormatOption(
            pipeline_options=html_pipeline_options,
            backend_options=html_backend_options,
        )
    },
)

# =====================================================================
# ENGINE FALLBACK EXTRACTED HELPER
# =====================================================================

async def is_cloudflare_blocked(page: Page) -> bool:
    """Checks page title and visible body text for Cloudflare block indicators."""
    try:
        title = (await page.title()).lower()
        # Extract visible rendered text instead of raw HTML source
        body_text = await page.evaluate(
            "() => document.body ? document.body.innerText.toLowerCase() : ''"
        )

        signatures = [
            "sorry, you have been blocked",
            "you are unable to access",
            "why have i been blocked?",
            "cloudflare ray id:",
            "attention required! | cloudflare",
        ]

        return "blocked" in title or any(sig in body_text for sig in signatures)
    except Exception:
        return True



async def fetch_page_html_with_fallback(url: str, timeout_ms: int = 30000) -> str:
    """Attempts page fetch via standard Chromium; falls back to Camoufox if Cloudflare blocked."""

    # Block signatures present in Cloudflare challenge HTML
    BLOCK_SIGNATURES = [
        "Sorry, you have been blocked",
        "You are unable to access",
        "Why have I been blocked?",
        "Cloudflare Ray ID:",
        "Attention Required! | Cloudflare",
    ]

    # 1. Primary Attempt: Standard Fast Chromium
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--ignore-certificate-errors"])
        try:
            page = await browser.new_page()
            response = await page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            
            content = await page.content()

            # Check for Cloudflare status OR block text in body content
            is_blocked = (response and response.status in (403, 503)) or any(
                sig in content for sig in BLOCK_SIGNATURES
            )

            if not is_blocked:
                return await _prepare_and_clean_dom(page)


            _LOG.warning("Cloudflare block (200 OK) detected on %s. Triggering Camoufox...", url)

            _LOG.warning(
                "Cloudflare block detected on %s (Body contained challenge text). Triggering Camoufox...",
                url,
            )

        except (PlaywrightTimeoutError, Exception) as err:
            _LOG.warning(
                "Standard Chromium failed for %s (%s). Falling back to Camoufox...", url, err
            )
        finally:
            if browser.is_connected():
                await browser.close()

    # 2. Fallback Attempt: Stealth Camoufox Engine
    _LOG.info("Scraping with Camoufox stealth browser: %s", url)
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--ignore-certificate-errors",
                "--no-sandbox",
            ],
        )
        try:
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            # Apply stealth evasions directly to page
            # Apply stealth using explicit class instance
            await Stealth().apply_stealth_async(page)

            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_timeout(3000)

            if await is_cloudflare_blocked(page):
                _LOG.error("Stealth Playwright was also blocked on %s", url)
            return await _prepare_and_clean_dom(page)
        finally:
            if browser.is_connected():
                await browser.close()



# --- Helpers ---
def _source_doc_id(source: str) -> uuid.UUID:
    """Return a deterministic document ID derived from the source URL."""
    from learning_platform.service import stable_doc_id  # noqa: TID251

    return uuid.UUID(stable_doc_id(source)[:32])


def create_toc_node(entries: list[TableOfContentsEntry], parent_id: uuid.UUID | None = None) -> DocumentNode:
    """Helper to build a canonical TableOfContents node."""
    return DocumentNode(
        id=uuid.uuid4(),
        parent_id=parent_id,
        content=TableOfContents(
            type="table_of_contents",
            toc_type=TableOfContentsType.AUTO,
            entries=entries,
        ),
        seq=0,
    )

def _write_tree_cache(tree: dict[str, Any]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(TREE_CACHE_FILE, "w") as f:
        json.dump(tree, f, indent=2)


def _normalize_url(url: str, base_url: str | None = None) -> str:
    if base_url:
        url = urljoin(base_url, url)
    parsed = urlparse(url)
    path = parsed.path.removesuffix("/")
    if not parsed.netloc:
        return path
    return f"{parsed.scheme}://{parsed.netloc.lower()}{path}"


def _is_bad_href(href: str) -> bool:
    return not href or href.startswith(("#", "javascript:", "mailto:", "tel:"))


def _is_same_origin(url: str, base_url: str) -> bool:
    return urlparse(url).netloc.lower() == urlparse(base_url).netloc.lower()


# =====================================================================
# PHASE 1: UNIVERSAL TREE DISCOVERY
# =====================================================================

async def discover_universal_structure(page: Page, start_url: str) -> dict[str, Any]:
    """Extract top header navigation tabs and sidebar hierarchy."""
    _LOG.info("Phase 1: discovering navigation hierarchy from %s", start_url)
    await page.goto(start_url, wait_until="networkidle", timeout=30000)

    parsed_start = urlparse(start_url)
    base_domain = f"{parsed_start.scheme}://{parsed_start.netloc}"

    top_tabs: list[dict[str, str]] = await page.evaluate(
        r"""
        ({ baseHost }) => {
            const headerNav = document.querySelector('header, nav[aria-label*="main"i], nav[class*="top"i], [role="banner"]');
            if (!headerNav) return [];

            const EXCLUDE_REGEX = /log\s*in|sign\s*in|sign\s*up|console|dashboard|pricing|billing|settings|account|register|contact/i;
            const anchors = Array.from(headerNav.querySelectorAll('a[href]'));

            return anchors.map(a => ({
                title: a.innerText.trim(),
                href: a.getAttribute('href') || ''
            })).filter(item => {
                if (!item.title || !item.href) return false;
                if (EXCLUDE_REGEX.test(item.title) || EXCLUDE_REGEX.test(item.href)) return false;
                if (/^(javascript|mailto|tel):/i.test(item.href)) return false;
                if (item.href.startsWith('#')) return false;

                try {
                    const u = new URL(item.href, location.origin);
                    if (u.host !== baseHost) return false;
                } catch {
                    return false;
                }
                return true;
            });
        }
        """,
        {"baseHost": parsed_start.netloc},
    )

    if not top_tabs:
        top_tabs = [{"title": "Main Documentation", "href": start_url}]

    tree: dict[str, Any] = {"units": [], "start_url": start_url}
    visited_urls: set[str] = set()

    for tab in top_tabs:
        tab_title: str = tab["title"] or "Documentation Section"
        tab_href: str = tab["href"]
        target_url: str = urljoin(base_domain, tab_href).split("#")[0]

        _LOG.info("Processing unit/tab '%s' -> %s", tab_title, target_url)

        try:
            await page.goto(target_url, wait_until="networkidle", timeout=20000)
        except PlaywrightError as exc:
            _LOG.warning("Skipping %s due to load issue: %s", tab_title, exc)
            continue

        sidebar_groups: list[dict[str, Any]] = await page.evaluate(
            r"""
            ({ baseHost }) => {
                const EXCLUDE_REGEX = /log\s*in|sign\s*in|sign\s*up|console|dashboard|pricing|billing|settings|account|register/i;
                const sidebar = document.querySelector('aside, nav[aria-label*="sidebar"i], nav[class*="sidebar"i], [class*="sidebar"i], [class*="drawer"i]');
                if (!sidebar) return [];

                const results = [];
                const headers = Array.from(sidebar.querySelectorAll('h2, h3, h4, h5, [class*="group"i] > *:first-child, [class*="header"i], [class*="title"i]'));

                if (headers.length > 0) {
                    for (let i = 0; i < headers.length; i++) {
                        const header = headers[i];
                        const title = header.innerText.trim();
                        if (!title || EXCLUDE_REGEX.test(title)) continue;

                        let container = header.parentElement;
                        const nextHeader = headers[i + 1] || null;
                        const candidates = [];
                        let el = header.nextElementSibling;
                        while (el && el !== nextHeader && !el.contains(nextHeader)) {
                            if (el.matches('ul, ol, div, section')) {
                                candidates.push(el);
                            }
                            el = el.nextElementSibling;
                        }

                        const seen = new Set();
                        const items = [];
                        for (const c of candidates) {
                            const links = Array.from(c.querySelectorAll('a[href]'));
                            for (const a of links) {
                                const href = a.getAttribute('href') || '';
                                if (/^(#|javascript:|mailto:|tel:)/.test(href)) continue;
                                const key = href + '|' + a.innerText.trim();
                                if (seen.has(key)) continue;
                                seen.add(key);
                                items.push({ title: a.innerText.trim(), href });
                            }
                        }

                        if (items.length > 0) {
                            results.push({ group_title: title, items });
                        }
                    }
                }

                if (results.length === 0) {
                    const allLinks = Array.from(sidebar.querySelectorAll('a[href]'));
                    results.push({
                        group_title: "General Topics",
                        items: allLinks.map(a => ({
                            title: a.innerText.trim(),
                            href: a.getAttribute('href') || ''
                        })).filter(i => i.title && i.href && !EXCLUDE_REGEX.test(i.title) && !EXCLUDE_REGEX.test(i.href) && !/^(#|javascript:|mailto:|tel:)/.test(i.href))
                    });
                }

                return results;
            }
            """,
            {"baseHost": parsed_start.netloc},
        )

        unit_entry: dict[str, Any] = {"unit_title": f"Unit: {tab_title}", "groups": []}
        tab_norm = _normalize_url(target_url)

        if _is_same_origin(target_url, base_domain) and tab_norm not in visited_urls:
            visited_urls.add(tab_norm)
            unit_entry["groups"].append(
                {
                    "group_title": tab_title or "Overview",
                    "pages": [{"title": tab_title or "Overview", "url": target_url}],
                }
            )

        for group in sidebar_groups:
            group_title: str = group["group_title"]
            group_pages: list[dict[str, str]] = []

            for item in group["items"]:
                href: str = item["href"]
                if _is_bad_href(href):
                    continue

                full_url: str = urljoin(base_domain, href).split("#")[0]
                norm_url = _normalize_url(full_url)

                if _is_same_origin(full_url, base_domain) and norm_url not in visited_urls:
                    visited_urls.add(norm_url)
                    group_pages.append({"title": item["title"], "url": full_url})

            if group_pages:
                unit_entry["groups"].append({"group_title": group_title, "pages": group_pages})

        if unit_entry["groups"]:
            tree["units"].append(unit_entry)

    await asyncio.to_thread(_write_tree_cache, tree)
    return tree

# =====================================================================
# INLINE TEXT & ANNOTATION PARSER HELPERS
# =====================================================================
def print_deep_docling_node(idx: int, item: Any, level: int = 0) -> None:
    """Prints exhaustive structural and pointer details for Docling AST nodes."""
    indent = "  " * level
    print(f"\n{indent}=== DEEP DEBUG NODE: {type(item).__name__} ===")
    print(f"{indent}Self Ref ($ref): {getattr(item, 'self_ref', 'N/A')}")
    print(f"{indent}Label: {getattr(item, 'label', 'N/A')}")
    print(f"{indent}Text: {repr(getattr(item, 'text', 'N/A'))}")
    print(f"{indent}Role: {repr(getattr(item, 'role', 'N/A'))}")

    text = getattr(item, "text", "") or ""
    if "[[CALLOUT_START" in text or "[[CALLOUT_END]]" in text:
        print("-" * 60)
        print(f"CALLOUT Item [{idx:03d}] | Type: {type(item).__name__} | Ref: {getattr(item, 'self_ref', None)}")
        print(f"CALLOUT Parent Ref: {getattr(item, 'parent', None)}")
        print(f"CALLOUT Text Content: {repr(text)}")
        print("-" * 60)


    # 1. Resolve Parent Reference
    parent = getattr(item, "parent", None)
    if parent:
        parent_target = getattr(parent, "cref", None) or getattr(parent, "$ref", None) or str(parent)
        print(f"{indent}Parent: {type(parent).__name__} -> Target: {parent_target}")
    else:
        print(f"{indent}Parent: None")

    # 2. Inspect Children Pointers
    children = getattr(item, "children", [])
    if children:
        child_refs = [
            getattr(c, "cref", None) or getattr(c, "$ref", None) or type(c).__name__
            for c in children
        ]
        print(f"{indent}Children ({len(children)}): {child_refs}")

    # 3. Inspect Provenance / Location (BBox)
    prov = getattr(item, "prov", None)
    if prov:
        print(f"{indent}Provenance (Page/BBox): {prov}")

    # 4. Table-Specific Metadata (if TableItem)
    if hasattr(item, "data") and item.data:
        grid = getattr(item.data, "grid", None) or getattr(item.data, "table_cells", [])
        print(f"{indent}Table Grid Shape: {len(grid)} rows")

# def print_docling_node_debug(item: Any, level: int = 0) -> None:
#     """Prints exhaustive debug info for any Docling AST node."""
#     indent = "  " * level
#     print(f"\n{indent}=== DEBUG NODE: {type(item).__name__} ===")
#     print(f"{indent}ID: {id(item)}")
#     print(f"{indent}Label: {getattr(item, 'label', 'N/A')}")
#     print(f"{indent}Text: {repr(getattr(item, 'text', 'N/A'))}")
#
#     # Parent Information
#     parent = getattr(item, "parent", None)
#     if parent:
#         print(f"{indent}Parent Type: {type(parent).__name__}")
#         print(f"{indent}Parent Label: {getattr(parent, 'label', 'N/A')}")
#         print(f"{indent}Parent Text: {repr(getattr(parent, 'text', 'N/A')[:30]) if hasattr(parent, 'text') else 'N/A'}")
#     else:
#         print(f"{indent}Parent: None")
#
#     # Raw Attributes Dictionary
#     if hasattr(item, "__dict__"):
#         print(f"{indent}Attributes: {list(item.__dict__.keys())}")


def _build_styled_text(docling_item: Any) -> StyledText:
    """Extracts all inline formatting annotations into precise TextRuns."""
    raw_text = getattr(docling_item, "text", "") or getattr(docling_item, "caption", "") or ""

    if not raw_text:
        return StyledText(runs=[])

    # 1. Priority: Check if the text contains injected DOM markers
    if MARKER_REGEX.search(raw_text):
        return parse_marked_text(raw_text)

    text_str = raw_text.strip()
    if not text_str:
        return StyledText(runs=[])

    # Extract direct style attributes (e.g. from table cells or enriched elements)
    item_color = getattr(docling_item, "color", "") or getattr(docling_item, "text_color", "") or ""
    item_bg_color = getattr(docling_item, "bg_color", "") or getattr(docling_item, "background_color", "") or ""

    docling_annotations = getattr(docling_item, "annotations", []) or []
    if not docling_annotations:
        if not docling_annotations:
            font_info = FontInfo(
                color=str(item_color) if item_color else "",
                background_color=str(item_bg_color) if item_bg_color else "",
            )
            return StyledText(runs=[TextRun(text=text_str, style=InlineStyle(font=font_info))])

    runs: list[TextRun] = []
    for ann in docling_annotations:
        ann_type = str(getattr(ann, "kind", "") or getattr(ann, "type", "")).lower()
        ann_text = getattr(ann, "text", text_str)

        color = getattr(ann, "color", "") or getattr(ann, "text_color", "") or item_color
        bg_color = getattr(ann, "bg_color", "") or getattr(ann, "background_color", "") or item_bg_color

        font_info = FontInfo(
            is_bold=ann_type in ["bold", "strong"],
            is_italic=ann_type in ["italic", "em"],
            is_underline=ann_type in ["underline"],
            color=getattr(ann, "color", "") or "",
            background_color=bg_color
        )

        if ann_type in ["code", "monospace"]:
            font_info.name = "monospace"

        style = InlineStyle(
            font=font_info,
        )

        link_target = getattr(ann, "url", "") or getattr(ann, "href", "") if ann_type in ["link", "url"] else ""

        runs.append(TextRun(text=ann_text, style=style, link_target=link_target))

    return StyledText(runs=runs if runs else [TextRun(text=text_str)])


import re


# Unified Regex to catch both [[LINK:...]] and [[CODE::...]] tags
# Match [[STYLE:flags::text]] or [[LINK:url::text]] or [[CODE::text]]
MARKER_REGEX = re.compile(r'\[\[(STYLE|LINK|CODE):*(.*?)\]\]')
URL_REGEX = re.compile(r'https?://[^\s>"]+')

def parse_marked_text(raw_text: str) -> StyledText:
    """Parses text containing inline markers into structured TextRuns with full combined FontInfo."""
    if not raw_text:
        return StyledText(runs=[])

    runs: list[TextRun] = []
    last_idx = 0

    for match in MARKER_REGEX.finditer(raw_text):
        start, end = match.span()
        token_type = match.group(1)
        payload = match.group(2)

        # 1. Plain text prior to match
        if start > last_idx:
            runs.append(TextRun(text=raw_text[last_idx:start]))

        # 2. Process Tag
        if token_type == "STYLE":
            # Format: "bold+italic::text" or "bold::text"
            if "::" in payload:
                flags_str, text = payload.split("::", 1)
            else:
                flags_str, text = "", payload

            flags = flags_str.lower().split("+")

            font_info = FontInfo(
                is_bold="bold" in flags,
                is_italic="italic" in flags,
                is_underline="underline" in flags,
            )

            runs.append(
                TextRun(
                    text=text,
                    style=InlineStyle(font=font_info),
                )
            )

        elif token_type == "LINK":
            if "::" in payload:
                url, text = payload.split("::", 1)
            else:
                url, text = "", payload
            clean_text = re.sub(r'[\uE000-\uF8FF]', '', text).strip()
            runs.append(
                TextRun(
                    text=clean_text or text,
                    link_target=url,
                    style=InlineStyle(font=FontInfo(is_underline=True)),
                )
            )

        elif token_type == "CODE":
            code_text = payload.lstrip(":")
            runs.append(
                TextRun(
                    text=code_text,
                    style=InlineStyle(font=FontInfo(name="monospace")),
                )
            )

        last_idx = end

    if last_idx < len(raw_text):
        runs.append(TextRun(text=raw_text[last_idx:]))

    return StyledText(runs=runs if runs else [TextRun(text=raw_text)])



def _extract_composite_text_from_node(item: Any, doc: Any) -> tuple[StyledText, set[int]]:
    """Recursively walks Docling children/groups to collect all text runs

    and tracks visited node memory IDs (ints) to prevent duplicate processing.
    """
    combined_runs: list[TextRun] = []
    visited_item_ids: set[int] = set()

    def _walk(target_item: Any):
        # Track by integer memory ID
        visited_item_ids.add(id(target_item))

        # 1. Collect direct text runs on this item
        if hasattr(target_item, "text") and target_item.text:
            styled = _build_styled_text(target_item)
            for run in styled.runs:
                if combined_runs and combined_runs[-1].text and run.text:
                    last_char = combined_runs[-1].text[-1]
                    first_char = run.text[0]
                    if not last_char.isspace() and not first_char.isspace() and first_char not in ".,;:!?')":
                        run.text = " " + run.text
                combined_runs.append(run)

        # 2. Recursively traverse child refs
        children = getattr(target_item, "children", []) or []
        for child_ref in children:
            ref_str = getattr(child_ref, "cref", None) or getattr(child_ref, "$ref", None) or str(child_ref)
            child_item = doc.find_item_by_ref(ref_str) if hasattr(doc, "find_item_by_ref") else None
            if child_item:
                _walk(child_item)

    _walk(item)
    return StyledText(runs=combined_runs), visited_item_ids

# =====================================================================
# DOCLING AST TO CANONICAL NODE MAPPER
# =====================================================================
_PERSISTABLE_URI_SCHEMES = ("http://", "https://", "file://")


def _resolve_picture_caption(item: Any, doc: Any) -> str:
    """Resolve a Docling picture caption (RefItem or plain text) to a string."""
    caption = getattr(item, "caption", None)
    if caption is None:
        return str(getattr(item, "text", "") or "")
    if isinstance(caption, str):
        return caption
    try:
        resolved = caption.resolve(doc) if hasattr(caption, "resolve") else None
        if resolved is not None:
            return str(getattr(resolved, "text", "") or "")
    except Exception:
        pass
    return ""


def _build_figure_content(item: Any, doc: Any) -> Figure:
    """Map a Docling ``PictureItem`` onto a fully-persistable canonical ``Figure``.

    The persistence contract (see ``DocumentImageRepository.save_for_document``)
    requires raw bytes on ``Figure.image_base64`` — that is the only field the
    repository upserts into ``lp_document_images``.  Inline data URIs produced by
    Docling's image fetching must never leak into ``image_uri`` because nodes are
    serialized verbatim into ``lp_documents.nodes_json``.
    """
    img_uri = ""
    pil_image = None
    image_ref = getattr(item, "image", None)
    if image_ref is not None:
        img_uri = str(getattr(image_ref, "uri", "") or "")
        try:
            pil_image = image_ref.pil_image
        except Exception as exc:
            _LOG.warning("Could not decode picture image for persistence: %s", exc)

    caption_txt = _resolve_picture_caption(item, doc)

    figure = Figure(
        type="figure",
        caption_text=caption_txt,
        alt_text=caption_txt,
    )

    if img_uri.startswith(_PERSISTABLE_URI_SCHEMES):
        figure.image_uri = img_uri

    if pil_image is not None:
        try:
            buf = io.BytesIO()
            pil_image.save(buf, format="PNG")
            image_bytes = buf.getvalue()
            figure.image_base64 = image_bytes
            figure.format = "PNG"
            figure.mimetype = "image/png"
            figure.width = float(pil_image.width)
            figure.height = float(pil_image.height)
            figure.size_bytes = len(image_bytes)
        except Exception as exc:
            _LOG.warning("Failed to encode picture for persistence: %s", exc)

    return figure


def convert_docling_to_nodes(html_content: str, url: str, slug: str = "debug") -> list[DocumentNode]:
    """Parses rendered HTML string using Docling and maps AST hierarchy to DocumentNodes."""

    result = _DOCLING_CONVERTER.convert_string(content=html_content, format=InputFormat.HTML)
    doc = result.document

    # Save debug AST dump
    ast_dump: list[dict[str, Any]] = []
    for idx, (item, level) in enumerate(doc.iterate_items()):
        item_text = getattr(item, "text", "") or ""
        item_label = getattr(item, "label", type(item).__name__)
        ast_dump.append({
            "index": idx,
            "level": level,
            "type": type(item).__name__,
            "label": str(item_label),
            "text_preview": item_text[:100] if isinstance(item_text, str) else "",
            "has_parent": hasattr(item, "parent") and item.parent is not None,
        })

    debug_dir = Path("debug_output")
    debug_dir.mkdir(exist_ok=True)
    ast_debug_file = debug_dir / f"docling_ast_{slug}.json"
    with open(ast_debug_file, "w", encoding="utf-8") as f:
        json.dump(ast_dump, f, indent=2)



    #for idx, (item, level )in enumerate(doc.iterate_items()):
        #print_deep_docling_node(idx, item, level)


    page_root = DocumentNode(
        id=uuid.uuid4(),
        parent_id=None,
        content=Paragraph(
            type="paragraph", text=StyledText(runs=[TextRun(text=f"Page Root: {url}")])
        ),
        level=0,
        source=SourceLocation(file=url),
    )

    docling_to_node_id: dict[int, uuid.UUID] = {}
    # Track list item reference mappings (maps item_id -> (list_node, list_item_obj))
    docling_to_list_item: dict[int, tuple[DocumentNode, ListItem]] = {}
    processed_ast_refs: set[int] = set()
    all_nodes: list[DocumentNode] = [page_root]
    seq_counter = 1

    heading_map = {
        "section_header": HeadingLevel.SECTION,
        "title": HeadingLevel.CHAPTER,
        "subtitle": HeadingLevel.SUBSECTION,
    }

    active_paragraph_node: DocumentNode | None = None
    current_list_node: DocumentNode | None = None
    current_list_group_id: int | None = None

    # 1. Collect all node $refs that belong to any table structure
    table_owned_refs: set[str] = set()


    for item, _level in doc.iterate_items():
        if isinstance(item, TableItem):
            if hasattr(item, "self_ref"):
                table_owned_refs.add(str(item.self_ref))
            for child_ref in getattr(item, "children", []):
                target = getattr(child_ref, "cref", None) or getattr(child_ref, "$ref", None) or str(child_ref)
                if target:
                    table_owned_refs.add(str(target))

    # Helper to resolve or create a ListBlock node
    def _get_or_create_list(parent_id_ref: uuid.UUID, style_type: ListStyle, group_id: int | None = None) -> DocumentNode:
        nonlocal seq_counter, current_list_node, current_list_group_id

        if current_list_node is not None and current_list_node.parent_id == parent_id_ref:
            if group_id is not None and current_list_group_id == group_id:
                return current_list_node

        new_list_node = DocumentNode(
            id=uuid.uuid4(),
            parent_id=parent_id_ref,
            content=ListBlock(type="list", style=style_type, items=[]),
            seq=seq_counter,
            source=SourceLocation(file=url, element_ref="list_block"),
        )
        seq_counter += 1
        all_nodes.append(new_list_node)

        current_list_node = new_list_node
        current_list_group_id = group_id
        return new_list_node

    # 2. Main Processing Loop

    # Place these state variables inside convert_docling_to_nodes, right before doc.iterate_items():
    in_callout = False
    active_callout_kind = NoteType.INFO
    accumulated_callout_runs: list[TextRun] = []
    callout_start_ref = ""


    for item, _level in doc.iterate_items():
        item_id = id(item)

        # Skip elements that were already aggregated into composite nodes (Callouts/Tables)
        if item_id in processed_ast_refs:
            continue



        self_ref_str = str(getattr(item, "self_ref", ""))

        parent_ref = getattr(item, "parent", None)
        parent_target_str = str(getattr(parent_ref, "cref", "") or getattr(parent_ref, "$ref", "") or "")

        # Skip elements inside tables
        if self_ref_str in table_owned_refs or parent_target_str in table_owned_refs:
            for child_ref in getattr(item, "children", []):
                target = getattr(child_ref, "cref", None) or getattr(child_ref, "$ref", None) or str(child_ref)
                if target:
                    table_owned_refs.add(str(target))
            if isinstance(item, TextItem):
                continue

        item_id = id(item)


        # Resolve parent ID
        parent_id = page_root.id
        parent_item_id: int | None = None
        if hasattr(item, "parent") and item.parent:
            parent_item_id = id(item.parent)
            if parent_item_id in docling_to_node_id:
                parent_id = docling_to_node_id[parent_item_id]

        raw_text = getattr(item, "text", "") or ""
        # =========================================================================
        # CALLOUT MARKER HANDLING (Insert Here: Right before GroupItem check)
        # =========================================================================

        # 1. CALLOUT START MARKER
        if "[[CALLOUT_START" in raw_text:
            in_callout = True
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            active_callout_kind = (
                NoteType.WARNING if "WARNING" in raw_text else NoteType.INFO
            )
            accumulated_callout_runs = []
            callout_start_ref = str(getattr(item, "self_ref", "callout_note"))

            clean_txt = (
                raw_text.replace("[[CALLOUT_START:INFO]]", "")
                .replace("[[CALLOUT_START:WARNING]]", "")
                .strip()
            )
            if clean_txt:
                parsed = parse_marked_text(clean_txt)
                accumulated_callout_runs.extend(parsed.runs)

            processed_ast_refs.add(item_id)
            continue

        # 2. CALLOUT END MARKER
        elif "[[CALLOUT_END]]" in raw_text:
            clean_txt = raw_text.replace("[[CALLOUT_END]]", "").strip()
            if clean_txt:
                parsed = parse_marked_text(clean_txt)
                accumulated_callout_runs.extend(parsed.runs)

            if accumulated_callout_runs or in_callout:
                note_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=Note(
                        type="note",
                        note_type=active_callout_kind,
                        text=StyledText(runs=accumulated_callout_runs),
                    ),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=callout_start_ref),
                )
                seq_counter += 1
                docling_to_node_id[item_id] = note_node.id
                all_nodes.append(note_node)

            in_callout = False
            accumulated_callout_runs = []
            active_paragraph_node = None
            processed_ast_refs.add(item_id)
            continue

        # 3. ACCUMULATE TEXT RUNS WHILE INSIDE A CALLOUT
        elif in_callout and isinstance(item, TextItem):
            if raw_text.strip():
                styled_txt = _build_styled_text(item)
                if accumulated_callout_runs and styled_txt.runs:
                    last_txt = accumulated_callout_runs[-1].text
                    first_txt = styled_txt.runs[0].text
                    if (
                            last_txt
                            and first_txt
                            and not last_txt[-1].isspace()
                            and not first_txt[0].isspace()
                    ):
                        styled_txt.runs[0].text = " " + first_txt

                accumulated_callout_runs.extend(styled_txt.runs)

            processed_ast_refs.add(item_id)
            continue

        # --- A. Structural Containers (GroupItems) ---
        if isinstance(item, GroupItem):

            raw_label = getattr(item, "label", "") or getattr(item, "name", "") or ""
            group_label = str(raw_label).lower()

            # Reset all paragraph and list accumulation states
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            # 1. Admonitions / Callouts
            is_callout = any(k in group_label for k in ["note", "warning", "tip", "callout", "admonition", "aside", "info"]) or getattr(item, "role", "") == "note"
            if is_callout:
                note_kind = NoteType.WARNING if "warning" in group_label else NoteType.INFO

                # Extract all text inside callout box recursively
                styled_txt, consumed_refs = _extract_composite_text_from_node(item, doc)
                processed_ast_refs.update(consumed_refs)

                callout_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=Note(type="note", note_type=note_kind, text=styled_txt),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label or "callout_note"),
                )
                seq_counter += 1
                docling_to_node_id[item_id] = callout_node.id
                all_nodes.append(callout_node)
                continue

            # 2. Top-Level List Container Groups
            elif "list" in group_label or group_label in ["unordered_list", "ordered_list"]:
                list_style_type = (
                    ListStyle.NUMBERED
                    if any(k in group_label for k in ["ordered", "ol", "numbered"])
                    else ListStyle.BULLET
                )
                list_node = _get_or_create_list(parent_id, list_style_type, group_id=item_id)
                docling_to_node_id[item_id] = list_node.id
                continue

            # 3. Sub-Groups inside List Items (e.g., #/groups/19, #/groups/20)
            elif parent_item_id in docling_to_list_item:
                docling_to_list_item[item_id] = docling_to_list_item[parent_item_id]
                docling_to_node_id[item_id] = docling_to_node_id[parent_item_id]
                continue

            # 4. Generic Sub-Groups - Pass-Through
            else:
                docling_to_node_id[item_id] = parent_id
                continue

        # --- B. Headings ---
        if hasattr(item, "label") and item.label in ["title", "section_header", "subtitle"]:
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            node_level = heading_map.get(item.label, HeadingLevel.SECTION)
            styled_txt = _build_styled_text(item)

            new_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=Heading(
                    type="heading",
                    level=node_level,
                    text=styled_txt,
                ),
                level=node_level,
                seq=seq_counter,
                source=SourceLocation(file=url, element_ref=str(item.label)),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = page_root.id
            all_nodes.append(new_node)
            continue

        # --- C. Figures & Pictures ---
        elif isinstance(item, PictureItem):
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            new_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=_build_figure_content(item, doc),
                seq=seq_counter,
                source=SourceLocation(file=url, element_ref="figure"),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = new_node.id
            all_nodes.append(new_node)
            continue

        # --- E. Code Blocks ---
        elif isinstance(item, CodeItem) or getattr(item, "label", "") == "code":


            # CRITICAL 1: Break paragraph accumulation immediately
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            code_text = getattr(item, "text", "") or ""
            lang = getattr(item, "code_language", "PYTHON") or ""

            # CRITICAL 2: If the parent is a SectionHeaderItem, detach it to page_root or true container
            # so it doesn't nest inside the Heading text!
            code_parent_id = parent_id
            if parent_item_id in docling_to_node_id:
                # Check if parent is heading/section_header
                parent_item_obj = doc.find_item_by_ref(parent_target_str) if hasattr(doc, "find_item_by_ref") else None
                if parent_item_obj and getattr(parent_item_obj, "label", "") in ["section_header", "title", "subtitle"]:
                    code_parent_id = page_root.id  # Attach at document root level instead of inside heading node

            code_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=code_parent_id,
                content=CodeBlock(type="code_block", code=code_text, language=lang),
                seq=seq_counter,
                source=SourceLocation(file=url, element_ref="code_block"),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = code_node.id
            all_nodes.append(code_node)
            continue
        # --- D. Text Items & List Items ---
        elif isinstance(item, TextItem):

            item_type = type(item).__name__
            item_label = str(getattr(item, "label", "")).lower()
            is_explicit_list_item = item_type == "ListItem" or item_label == "list_item"

            # --- D1: Explicit ListItem AST Node ---
            if is_explicit_list_item:
                active_paragraph_node = None
                target_list_node = _get_or_create_list(parent_id, ListStyle.BULLET, group_id=parent_item_id)

                styled_txt = _build_styled_text(item)

                list_item_obj = ListItem(
                    text=styled_txt,
                    checked=getattr(item, "checked", None),
                )
                target_list_node.content.items.append(list_item_obj)

                docling_to_list_item[item_id] = (target_list_node, list_item_obj)
                docling_to_node_id[item_id] = target_list_node.id
                continue

            # --- D2: TextItem Inside A Nested List Item Sub-Group ---
            if parent_item_id in docling_to_list_item:
                active_paragraph_node = None
                target_list_node, target_list_item = docling_to_list_item[parent_item_id]
                docling_to_node_id[item_id] = target_list_node.id

                styled_txt = _build_styled_text(item)
                if styled_txt.runs:
                    if target_list_item.text.runs:
                        last_txt = target_list_item.text.runs[-1].text
                        first_txt = styled_txt.runs[0].text
                        if last_txt and first_txt and not last_txt[-1].isspace() and not first_txt[0].isspace():
                            styled_txt.runs[0].text = " " + first_txt
                    target_list_item.text.runs.extend(styled_txt.runs)
                continue

            # --- D3: Standard Paragraphs & Paragraph Continuation Merging ---
            current_list_node = None
            current_list_group_id = None

            raw_text = getattr(item, "text", "") or ""
            if not raw_text.strip():
                continue

            styled_txt = _build_styled_text(item)

            if active_paragraph_node and active_paragraph_node.parent_id == parent_id and isinstance(active_paragraph_node.content, Paragraph):
                existing_p = active_paragraph_node.content
                if existing_p.text.runs and styled_txt.runs:
                    last_text = existing_p.text.runs[-1].text
                    first_text = styled_txt.runs[0].text
                    if last_text and first_text and not last_text[-1].isspace() and not first_text[0].isspace() and first_text[0] not in ".,;:!?')":
                        styled_txt.runs[0].text = " " + first_text
                existing_p.text.runs.extend(styled_txt.runs)
                docling_to_node_id[item_id] = active_paragraph_node.id
                continue

            new_p_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=Paragraph(type="paragraph", text=styled_txt),
                seq=seq_counter,
                source=SourceLocation(file=url, element_ref="paragraph"),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = new_p_node.id
            all_nodes.append(new_p_node)
            active_paragraph_node = new_p_node
            continue



        # --- F. Tables ---
        elif isinstance(item, TableItem):
            active_paragraph_node = None
            current_list_node = None
            current_list_group_id = None

            rows: list[TableRow] = []
            headers: list[str] = []

            if hasattr(item, "data") and item.data:
                if hasattr(item.data, "grid") and item.data.grid:
                    cells_matrix = item.data.grid
                elif hasattr(item.data, "table_cells") and item.data.table_cells:
                    num_cols = getattr(item.data, "num_cols", 1) or 1
                    flat_cells = item.data.table_cells
                    cells_matrix = [
                        flat_cells[i : i + num_cols]
                        for i in range(0, len(flat_cells), num_cols)
                    ]
                else:
                    cells_matrix = []

                for row_idx, row_cells in enumerate(cells_matrix):
                    canonical_cells: list[CanTableCell] = []
                    is_header_row = (row_idx == 0)

                    for cell in row_cells:
                        is_cell_header = (
                            getattr(cell, "column_header", False)
                            or getattr(cell, "row_header", False)
                            or is_header_row
                        )

                        if hasattr(cell, "annotations") and cell.annotations:
                            cell_runs = _build_styled_text(cell).runs
                        else:
                            cell_str = (getattr(cell, "text", "") or "").strip()
                            if not cell_str and hasattr(cell, "children") and cell.children:
                                comp_text, _ = _extract_composite_text_from_node(cell, doc)
                                cell_runs = comp_text.runs
                            else:
                                cell_runs = [TextRun(text=cell_str)]

                        cell_title = "".join(r.text for r in cell_runs).strip()
                        if is_header_row and cell_title:
                            headers.append(cell_title)

                        font_info = FontInfo(
                            is_bold=getattr(cell, "is_bold", False) or is_cell_header,
                            is_italic=getattr(cell, "is_italic", False),
                            is_underline=getattr(cell, "is_underline", False),
                            color=getattr(cell, "color", "") or getattr(cell, "text_color", ""),
                        )

                        cell_style = CellStyle(
                            font=font_info,
                            background_color=getattr(cell, "background_color", "") or getattr(cell, "bg_color", ""),
                            border_color=getattr(cell, "border_color", ""),
                            border_width=float(getattr(cell, "border_width", 0.0) or 0.0),
                            padding=float(getattr(cell, "padding", 0.0) or 0.0),
                            custom_css=getattr(cell, "custom_css", {}) or {},
                        )

                        raw_h_align = str(getattr(cell, "alignment", "left")).lower()
                        h_alignment = (
                            HorizontalAlignment(raw_h_align)
                            if raw_h_align in HorizontalAlignment._value2member_map_
                            else HorizontalAlignment.LEFT
                        )

                        raw_v_align = str(getattr(cell, "vertical_alignment", "top")).lower()
                        v_alignment = (
                            VerticalAlignment(raw_v_align)
                            if raw_v_align in VerticalAlignment._value2member_map_
                            else VerticalAlignment.TOP
                        )

                        canonical_cells.append(
                            CanTableCell(
                                content=cell_runs,
                                header=is_cell_header,
                                row_span=getattr(cell, "row_span", 1),
                                col_span=getattr(cell, "col_span", 1),
                                alignment=h_alignment,
                                vertical_alignment=v_alignment,
                                cell_style=cell_style,
                            )
                        )

                    if canonical_cells:
                        rows.append(TableRow(cells=canonical_cells, is_header=is_header_row))

            fallback_col_count = len(rows[0].cells) if rows else 0
            calculated_cols = getattr(item.data, "num_cols", None) if hasattr(item, "data") else None

            new_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=TableBlock(
                    type="table",
                    rows=rows,
                    headers=headers,
                    caption=getattr(item, "caption", "") or "",
                    column_count=calculated_cols or len(headers) or fallback_col_count,
                    row_count=len(rows),
                ),
                seq=seq_counter,
                source=SourceLocation(file=url, element_ref="table"),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = new_node.id
            all_nodes.append(new_node)
            continue

    return all_nodes

async def select_preferred_language_tab(page: Page, preferences: list[str]) -> None:
    """Interacts with tab selectors on the page and selects the highest-priority language available."""
    await page.evaluate(
        r"""
        (preferences) => {
            // Locate all tab container groups on the page
            const tabGroups = document.querySelectorAll(
                '[role="tablist"], [class*="tab"], [class*="code-tabs"], [class*="switcher"]'
            );

            tabGroups.forEach((group) => {
                // Find all clickable tab elements inside the container
                const tabs = Array.from(
                    group.querySelectorAll('button, [role="tab"], a, li, span')
                );

                if (tabs.length === 0) return;

                // Match available tab text against preference order
                for (const pref of preferences) {
                    const targetTab = tabs.find((tab) => {
                        const tabText = (tab.textContent || '').trim().toLowerCase();
                        return tabText === pref.toLowerCase();
                    });

                    if (targetTab) {
                        targetTab.click();
                        break; // Move to next tab group after clicking highest priority tab
                    }
                }
            });
        }
        """,
        preferences,
    )
    # Give the UI a moment to switch rendered code blocks
    await page.wait_for_timeout(300)


async def _prepare_and_clean_dom(page: Page) -> str:
    """Extracted helper that runs your exact JS DOM annotations and returns cleaned HTML."""
    config = ScraperConfig()
    extractor = PageExtractor(config)
    await extractor.hydrate_lazy_images(page)

    preferred_languages = ["python", "java", "typescript", "go", "cli", "curl"]
    await select_preferred_language_tab(page, preferred_languages)

    # Execute your existing DOM cleaning JS script
    await page.evaluate(r"""
        () => {
            const mainContent = document.querySelector('main, article, [role="main"]') || document.body;

            // 0. Absolutize image sources — Docling receives only the serialized
            // HTML string, so relative src paths would be unresolvable downstream.
            mainContent.querySelectorAll('img').forEach(img => {
                const raw = img.getAttribute('src') || '';
                if (raw && !/^(https?:|data:|blob:|file:)/i.test(raw)) {
                    try { img.setAttribute('src', new URL(raw, location.href).href); } catch (e) {}
                }
            });

            // 1. Remove non-content UI elements safely (avoid broad class names like 'action' or 'widget')
            const selectorsToRemove = [
                'script', 'style', 'nav', 'footer', 'iframe', 'svg', 'button',
                'header:not(main header, article header, [role="main"] header)',
                '[aria-label*="navigation"i]', '[class*="sidebar"i]', '[class*="cookie"i]',
                '[class*="feedback"i]', '[class*="copy-button"i]', '[id*="feedback"i]', 'form'
            ];
            mainContent.querySelectorAll(selectorsToRemove.join(',')).forEach(el => el.remove());

            mainContent.querySelectorAll('[style*="color"], font[color]').forEach(el => {
                const computedColor = window.getComputedStyle(el).color;
                // Check if color is non-default/transparent
                if (computedColor && computedColor !== 'rgba(0, 0, 0, 0)' && computedColor !== 'rgb(0, 0, 0)') {
                    el.setAttribute('data-font-color', computedColor);
                }
            });
            mainContent.querySelectorAll('strong, b, em, i').forEach(el => {
                const isBold = !!el.closest('strong, b');
                const isItalic = !!el.closest('em, i');

                const flags = [];
                if (isBold) flags.push('bold');
                if (isItalic) flags.push('italic');

                const text = (el.textContent || '').trim();
                if (text && flags.length) {
                    el.replaceWith(document.createTextNode(`[[STYLE:${flags.join('+')}::${text}]]`));
                }
            });
            // 2. Wrap/tag callout boxes so HTML parsing recognizes them as aside/note
            const calloutSelectors = 'aside, [class*="callout"i], [class*="admonition"i], [class*="note"i], [class*="callout-box"i], [class*="alert"i]';


            mainContent.querySelectorAll(calloutSelectors).forEach(callout => {
                // Determine type (warning vs note/info)
                const className = (callout.className || '').toLowerCase();
                const kind = className.includes('warning') || className.includes('alert') ? 'WARNING' : 'INFO';

                // 1. Use document.createElement instead of mainContent.createElement
                const startMarker = document.createElement('span');
                startMarker.textContent = `[[CALLOUT_START:${kind}]] `;
                callout.prepend(startMarker);

                // 2. Use document.createElement instead of mainContent.createElement
                const endMarker = document.createElement('span');
                endMarker.textContent = ` [[CALLOUT_END]]`;
                callout.append(endMarker);
            });


            // Helper to clean private-use icon glyphs and normalize space
            const cleanText = (str) => {
                return (str || '')
                    .replace(/[\uE000-\uF8FF]/g, '') // Strip Private Use Area icons
                    .replace(/\s+/g, ' ')            // Collapse multiple whitespace chars
                    .trim();
            };

            // 2. Tag Inline Code First (Exclude pre blocks)
            mainContent.querySelectorAll('code').forEach(code => {
                if (!code.closest('pre')) {
                    const rawText = code.textContent || '';
                    const text = cleanText(rawText);
                    if (text) {
                        const hasLeadSpace = /^\s/.test(rawText);
                        const hasTrailSpace = /\s$/.test(rawText);

                        const leadSpace = hasLeadSpace ? ' ' : '';
                        const trailSpace = hasTrailSpace ? ' ' : '';

                        const replacement = leadSpace + '[[CODE::' + text + ']]' + trailSpace;
                        code.replaceWith(document.createTextNode(replacement));
                    }
                }
            });

            // 3. Tag Links
            mainContent.querySelectorAll('a[href]').forEach(a => {
                const href = a.getAttribute('href') || '';
                const rawText = a.textContent || '';
                const text = cleanText(rawText);

                if (text && !href.startsWith('#') && !href.startsWith('javascript:')) {
                    const hasLeadSpace = /^\s/.test(rawText);
                    const hasTrailSpace = /\s$/.test(rawText);

                    const leadSpace = hasLeadSpace ? ' ' : '';
                    const trailSpace = hasTrailSpace ? ' ' : '';

                    const replacement = leadSpace + '[[LINK:' + href + '::' + text + ']]' + trailSpace;
                    a.replaceWith(document.createTextNode(replacement));
                }
            });

            // 4. Safely fix inline boundary spacing on text nodes without destroying child DOM elements
            const inlineElements = mainContent.querySelectorAll('strong, b, span, em');
            inlineElements.forEach(el => {
                if (el.nextSibling && el.nextSibling.nodeType === Node.TEXT_NODE) {
                    if (el.nextSibling.textContent.length > 0 &&
                        !el.nextSibling.textContent.startsWith(' ') &&
                        !el.textContent.endsWith(' ')) {
                        el.nextSibling.textContent = ' ' + el.nextSibling.textContent;
                    }
                }
                if (el.previousSibling && el.previousSibling.nodeType === Node.TEXT_NODE) {
                    if (el.previousSibling.textContent.length > 0 &&
                        !el.previousSibling.textContent.endsWith(' ') &&
                        !el.textContent.startsWith(' ')) {
                        el.previousSibling.textContent = el.previousSibling.textContent + ' ';
                    }
                }
            });

            mainContent.querySelectorAll('ol > li, ul > li, [role="Listitem"]').forEach(li => {
                li.normalize();
            });
        }
    """)
    return await page.content()


# =====================================================================
# SCRAPER INTEGRATION
# =====================================================================
async def scrape_page_to_nodes(url: str) -> list[DocumentNode]:
    """Navigates, cleans DOM in-browser, and passes canonical HTML to Docling."""
    _LOG.info("Scraping canonical nodes from: %s", url)


    cleaned_html = await fetch_page_html_with_fallback(url)

    # Save HTML debug dump
    debug_dir = Path("debug_output")
    debug_dir.mkdir(exist_ok=True)
    slug = urlparse(url).path.replace("/", "_").strip("_") or "index"

    html_debug_file = debug_dir / f"docling_input_{slug}.html"
    html_debug_file.write_text(cleaned_html, encoding="utf-8")
    _LOG.debug("Saved Docling HTML input to: %s", html_debug_file)

    return await asyncio.to_thread(convert_docling_to_nodes, cleaned_html, url, slug)


# =====================================================================
# MAIN PIPELINE
# =====================================================================

async def scrape_url_to_canonical_document(
    url: str,
    walk_child_pages: bool = False,
    partition_config: Optional[PartitionConfig] = None,
) -> DocumentEnvelope:
    partition_config = partition_config or PartitionConfig()
    partitioner = DocumentTreePartitioner(partition_config)
    site_title = urlparse(url).netloc or "Documentation"

    # Single Page Mode
    if not walk_child_pages:
        nodes = await scrape_page_to_nodes(url)
        if nodes:
            page_root = nodes[0]
            single_toc = create_toc_node(
                entries=[TableOfContentsEntry(label=site_title, page_number=1, node_id=page_root.id, indent_level=0)],
                parent_id=page_root.id,
            )
            nodes.insert(1, single_toc)

        doc = CanonicalDocument(
            id=_source_doc_id(url),
            source=url,
            title=site_title,
            metadata=DocumentMetadata(title=site_title, file_type="web_scrape"),
            nodes=nodes,
        )
        doc.rebuild_index()

        return DocumentEnvelope(
            id=uuid.uuid4(),
            source=url,
            documents=[doc],
        )

    # Multi-page / Structure Walk Mode
    # Fetch structure tree using the fallback engine
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        tree = await discover_universal_structure(page, url)
        await browser.close()

    partition_specs = partitioner.partition_tree(tree, site_title)
    semaphore = asyncio.Semaphore(4)

    async def scrape_single_item(item_url: str) -> List[DocumentNode]:
        async with semaphore:
            try:
                return await scrape_page_to_nodes(item_url)
            except Exception as e:
                _LOG.warning("Failed to extract nodes from %s: %s", item_url, e)
                return []


    canonical_documents: List[CanonicalDocument] = []

    for spec in partition_specs:
        book_root_id = uuid.uuid4()
        book_root = DocumentNode(
            id=book_root_id,
            parent_id=None,
            content=Paragraph(
                type="paragraph",
                text=StyledText(runs=[TextRun(text=f"Book Root: {spec.title}")]),
            ),
            level=0,
            page=1,
        )

        book_nodes: List[DocumentNode] = [book_root]
        group_toc_entries: List[TableOfContentsEntry] = []

        # Determine the primary source URL for this specific book
        # Falls back to root entry URL if spec.pages happens to be empty
        book_source_url = spec.pages[0]["url"] if spec.pages else url

        # Scrape pages in spec concurrently
        page_tasks = [scrape_single_item(pg["url"]) for pg in spec.pages]
        extracted_pages = await asyncio.gather(*page_tasks)
        _LOG.debug(
            "Scraped spec '%s': %d page(s)",
            spec.title,
            len(extracted_pages),
        )

        for pg_info, page_nodes in zip(spec.pages, extracted_pages):
            if not page_nodes:
                continue

            pg_title = pg_info.get("title", "Page")
            page_root = page_nodes[0]
            page_root.parent_id = book_root_id

            group_toc_entries.append(
                TableOfContentsEntry(
                    label=pg_title,
                    node_id=page_root.id,
                    indent_level=0,
                )
            )
            book_nodes.extend(page_nodes)

        if group_toc_entries:
            group_toc_node = create_toc_node(group_toc_entries, parent_id=book_root_id)
            book_nodes.insert(1, group_toc_node)

        # Post-Processing: Node Threshold Slice Guard
        # If a spec produced too many nodes (e.g., > 500), chunk into sub-documents
        if len(book_nodes) > partition_config.max_nodes_per_book:
            _LOG.info("Book '%s' exceeded max node threshold (%d nodes). Splitting...", spec.title, len(book_nodes))
            # Optionally split here or tag metadata for downstream processing

        doc = CanonicalDocument(
            id=_source_doc_id(book_source_url),
            source=book_source_url,
            title=spec.title,
            metadata=DocumentMetadata(
                title=spec.title,
                file_type="web_scrape",
                extra={"unit": spec.unit_title, "group": spec.group_title, "root_entry_url": url},
            ),
            nodes=book_nodes,
        )
        doc.rebuild_index()
        canonical_documents.append(doc)
        _LOG.debug(
            "Built canonical document '%s' nodes=%d source=%s",
            spec.title,
            len(book_nodes),
            book_source_url,
        )

    # Package into Document Envelope
    return DocumentEnvelope(
        id=uuid.uuid4(),
        source=url,
        documents=canonical_documents,
    )


async def scrape_url_to_canonical_document_old(
    url: str, walk_child_pages: bool = True
) -> CanonicalDocument:
    """Scrapes a URL into a unified CanonicalDocument with multi-level TOC generation."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--ignore-certificate-errors"])
        try:
            page = await browser.new_page()
            site_title = urlparse(url).netloc or "Documentation"

            # ---------------------------------------------------------
            # CASE 1: Single Page Mode (No Child Walking)
            # ---------------------------------------------------------
            if not walk_child_pages:
                nodes = await scrape_page_to_nodes(page, url)

                # Insert Single-Entry TOC at top of page root
                if nodes:
                    page_root = nodes[0]
                    single_toc = create_toc_node(
                        entries=[
                            TableOfContentsEntry(
                                label=site_title,
                                page_number=1,
                                node_id=page_root.id,
                                indent_level=0,
                            )
                        ],
                        parent_id=page_root.id,
                    )
                    # Insert TOC right after page root
                    nodes.insert(1, single_toc)

                doc = CanonicalDocument(
                    source=url,
                    title=site_title,
                    metadata=DocumentMetadata(title=site_title, file_type="web_scrape"),
                    nodes=nodes,
                )
                doc.rebuild_index()
                return doc

            # ---------------------------------------------------------
            # PHASE 1: Discover Navigation Hierarchy Tree
            # ---------------------------------------------------------
            tree = await discover_universal_structure(page, url)

            # Master Root Node for the entire canonical document
            doc_root_id = uuid.uuid4()
            root_node = DocumentNode(
                id=doc_root_id,
                parent_id=None,
                content=Paragraph(
                    type="paragraph",
                    text=StyledText(runs=[TextRun(text=f"Documentation Root: {site_title}")]),
                ),
                level=0,
                page=1,
            )

            all_canonical_nodes: list[DocumentNode] = [root_node]
            master_toc_entries: list[TableOfContentsEntry] = []

            # ---------------------------------------------------------
            # PHASE 2 & 3: Crawl Child Pages & Build Group Hierarchy
            # ---------------------------------------------------------
            semaphore = asyncio.Semaphore(4)

            async def scrape_single_item(item_url: str) -> list[DocumentNode]:
                async with semaphore:
                    ctx_page = await browser.new_page()
                    try:
                        return await scrape_page_to_nodes(ctx_page, item_url)
                    except Exception as e:
                        _LOG.warning("Failed to extract nodes from %s: %s", item_url, e)
                        return []
                    finally:
                        await ctx_page.close()

            # Iterate through discovered Units and Groups
            for unit in tree.get("units", []):
                unit_title = unit.get("unit_title", "Unit")

                # Master TOC Unit Header
                master_toc_entries.append(TableOfContentsEntry(label=unit_title, indent_level=0))

                for group in unit.get("groups", []):
                    group_title = group.get("group_title", "Group")

                    # Create a Structural Group Container Node
                    group_node_id = uuid.uuid4()
                    group_node = DocumentNode(
                        id=group_node_id,
                        parent_id=doc_root_id,
                        content=Paragraph(
                            type="paragraph",
                            text=StyledText(runs=[TextRun(text=f"Group: {group_title}")]),
                        ),
                        level=1,
                    )
                    all_canonical_nodes.append(group_node)

                    # Master TOC Group Header
                    master_toc_entries.append(
                        TableOfContentsEntry(label=group_title, indent_level=1)
                    )

                    group_pages = group.get("pages", [])
                    group_toc_entries: list[TableOfContentsEntry] = []

                    # Scrape all child pages in this group concurrently
                    page_tasks = [scrape_single_item(pg["url"]) for pg in group_pages]
                    extracted_pages = await asyncio.gather(*page_tasks)

                    # Attach extracted page trees to group node
                    for pg_info, page_nodes in zip(group_pages, extracted_pages):
                        if not page_nodes:
                            continue

                        pg_title = pg_info.get("title", "Page")
                        page_root = page_nodes[0]
                        page_root.parent_id = group_node_id

                        # Track TOC entries for both Group TOC and Master TOC
                        entry = TableOfContentsEntry(
                            label=pg_title,
                            node_id=page_root.id,
                            indent_level=2,
                        )
                        group_toc_entries.append(
                            TableOfContentsEntry(
                                label=pg_title, node_id=page_root.id, indent_level=0
                            )
                        )
                        master_toc_entries.append(entry)

                        all_canonical_nodes.extend(page_nodes)

                    # Insert Per-Group TOC at start of group node
                    if group_toc_entries:
                        group_toc_node = create_toc_node(
                            group_toc_entries, parent_id=group_node_id
                        )
                        all_canonical_nodes.append(group_toc_node)

            # ---------------------------------------------------------
            # CASE 2 & 3 MASTER TOC INJECTION
            # ---------------------------------------------------------
            if master_toc_entries:
                master_toc_node = create_toc_node(master_toc_entries, parent_id=doc_root_id)
                # Insert master TOC right below the main document root
                all_canonical_nodes.insert(1, master_toc_node)

            # Reconstruct tree and build node lookup index
            canonical_doc = CanonicalDocument(
                source=url,
                title=site_title,
                metadata=DocumentMetadata(title=site_title, file_type="web_scrape"),
                nodes=all_canonical_nodes,
            )

            canonical_doc.rebuild_index()
            return canonical_doc

        finally:
            await browser.close()
