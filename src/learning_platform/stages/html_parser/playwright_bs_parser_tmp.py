# ruff: noqa: E501
"""Scrape a web page into a CanonicalDocument via Docling HTML mapping.

Phase 2 entry point: this module bypasses the PDF translation by feeding
the rendered HTML straight into Docling and mapping its AST onto the
canonical ``DocumentNode`` model.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import uuid
from pathlib import Path
from typing import Any, Optional, List
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PaginatedPipelineOptions
from docling.document_converter import DocumentConverter, HTMLFormatOption
from docling_core.types.doc import (
    CodeItem,
    GroupItem,
    TableItem,
    TextItem,
    PictureItem,
    ListItem,
)
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from learning_platform.models.document import DocumentEnvelope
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
    ListStyle,
    ListBlock,
    Figure,
    Link,
)
from learning_platform.stages.html_parser import ScraperConfig
from learning_platform.stages.html_parser.document_partition import DocumentTreePartitioner
from learning_platform.stages.html_parser.extractor import PageExtractor
from learning_platform.stages.html_parser.partitioning_strategy import PartitionConfig

_LOG = logging.getLogger(__name__)

OUTPUT_DIR = Path("created_pdfs")
TREE_CACHE_FILE = OUTPUT_DIR / "universal_navigation_tree.json"
IMAGE_RESOLUTION_SCALE = 2.0
html_pipeline_options = PaginatedPipelineOptions()
html_pipeline_options.generate_page_images = True
html_pipeline_options.images_scale = IMAGE_RESOLUTION_SCALE


# Global Docling converter instance configured for HTML
_DOCLING_CONVERTER = DocumentConverter(
    allowed_formats=[InputFormat.HTML],
    format_options={InputFormat.HTML: HTMLFormatOption(pipeline_options=html_pipeline_options)},
)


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
# HTML PRE-PROCESSING & ANNOTATION PARSER HELPERS
# =====================================================================


def preprocess_html_for_docling(raw_html: str) -> str:
    """Sanitizes raw HTML payload into canonical body content prior to Docling conversion."""
    soup = BeautifulSoup(raw_html, "html.parser")

    # 1. Strip non-content / layout overhead
    for tag in soup(["script", "style", "header", "footer", "nav", "svg", "iframe"]):
        tag.decompose()

    # 2. Extract core semantic document container
    main_content = (
        soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"})
    )
    target = main_content if main_content else soup.body

    if not target:
        return raw_html

    # 3. Standardize Admonitions/Callouts into recognizable semantic blocks
    for callout in target.find_all(
        ["div", "aside"], class_=lambda c: c and "callout" in c.lower()
    ):
        callout.name = "blockquote"
        callout["data-docling-type"] = "admonition"

    return str(target)


def _build_styled_text(docling_item: Any) -> StyledText:
    """Extracts inline formatting annotations (bold, italic, links) from Docling items."""
    text_str = getattr(docling_item, "text", "") or ""
    text_str = text_str.strip()

    if not text_str:
        return StyledText(runs=[])

    runs: list[TextRun] = []
    annotations = getattr(docling_item, "annotations", []) or []

    if not annotations:
        return StyledText(runs=[TextRun(text=text_str)])

    for ann in annotations:
        ann_type = getattr(ann, "kind", "") or getattr(ann, "type", "")
        ann_text = getattr(ann, "text", text_str)

        style = InlineStyle()
        link_target = ""

        if ann_type in ["bold", "strong"]:
            style.font = FontInfo(is_bold=True)
        elif ann_type in ["italic", "em"]:
            style.font = FontInfo(is_italic=True)
        elif ann_type in ["code", "monospace"]:
            style.font = FontInfo(name="monospace")
        elif ann_type in ["link", "url"]:
            link_target = getattr(ann, "url", "") or getattr(ann, "href", "")

        runs.append(TextRun(text=ann_text, style=style, link_target=link_target))

    if not runs:
        runs = [TextRun(text=text_str)]

    return StyledText(runs=runs)


def map_docling_item_to_canonical(
    item: Any, url: str, parent_id: uuid.UUID
) -> tuple[ContentBlock | None, int]:
    """Maps a single Docling AST element to canonical node content payload."""
    node_content: ContentBlock | None = None
    node_level = 0

    heading_map = {
        "title": HeadingLevel.CHAPTER,
        "section_header": HeadingLevel.SECTION,
        "subtitle": HeadingLevel.SUBSECTION,
    }

    # Headings
    if hasattr(item, "label") and item.label in ["title", "section_header", "subtitle"]:
        node_level = heading_map.get(item.label, HeadingLevel.SECTION)
        node_content = Heading(
            type="heading",
            level=node_level,
            text=_build_styled_text(item),
        )

    # List Items
    elif isinstance(item, ListItem):
        is_numbered = getattr(item, "is_ordered", False)
        node_content = ListBlock(
            type="list",
            style=ListStyle.NUMBERED if is_numbered else ListStyle.BULLET,
            items=[ListItem(text=_build_styled_text(item))],
        )

    # Text & Paragraphs
    elif isinstance(item, TextItem):
        text_str = item.text.strip()
        if text_str:
            styled_txt = _build_styled_text(item)
            if len(styled_txt.runs) == 1 and styled_txt.runs[0].link_target:
                node_content = Link(
                    type="link",
                    link_type="external",
                    text=styled_txt,
                    url=styled_txt.runs[0].link_target,
                )
            else:
                node_content = Paragraph(type="paragraph", text=styled_txt)

    # Code Blocks
    elif isinstance(item, CodeItem):
        node_content = CodeBlock(
            type="code_block",
            code=getattr(item, "text", ""),
            language=getattr(item, "code_language", "") or "text",
        )

    # Tables
    elif isinstance(item, TableItem):
        rows = []
        headers = []
        if hasattr(item, "data") and item.data:
            for row_idx, row in enumerate(item.data.table_cells):
                cells = []
                is_header = row_idx == 0
                for cell in row:
                    cell_text = cell.text or ""
                    if is_header:
                        headers.append(cell_text)
                    cells.append(
                        CanTableCell(
                            content=[TextRun(text=cell_text)],
                            header=is_header,
                            row_span=getattr(cell, "row_span", 1),
                            col_span=getattr(cell, "col_span", 1),
                        )
                    )
                if cells:
                    rows.append(TableRow(cells=cells, is_header=is_header))

        node_content = TableBlock(
            type="table",
            rows=rows,
            headers=headers,
            caption=getattr(item, "caption", "") or "",
        )

    # Figures & Pictures
    elif isinstance(item, PictureItem):
        img_uri = getattr(getattr(item, "image", None), "uri", "") or getattr(
            item, "uri", ""
        )
        caption = (
            getattr(item, "caption", "") or getattr(item, "text", "") or ""
        )
        node_content = Figure(
            type="figure", image_uri=str(img_uri), caption_text=caption, alt_text=caption
        )

    return node_content, node_level


# =====================================================================
# DOCLING AST TO CANONICAL NODE MAPPER
# =====================================================================


def convert_docling_to_nodes(html_content: str, url: str) -> list[DocumentNode]:
    """Phase 2 Pipeline: Sanitizes HTML -> Docling AST -> Canonical Document Nodes."""

    # Pass 1: Clean HTML to decouple layout/navigation noise
    clean_html = preprocess_html_for_docling(html_content)

    # Pass 2: Execute Docling Conversion
    result = _DOCLING_CONVERTER.convert_string(
        content=clean_html, format=InputFormat.HTML
    )
    doc = result.document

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
    all_nodes: list[DocumentNode] = [page_root]
    seq_counter = 1

    # Pass 3: Map Docling AST Items to Nodes
    for item, _level in doc.iterate_items():
        item_id = id(item)

        # Resolve parent ID
        parent_id = page_root.id
        if hasattr(item, "parent") and item.parent:
            parent_item_id = id(item.parent)
            if parent_item_id in docling_to_node_id:
                parent_id = docling_to_node_id[parent_item_id]

        # Handle Container/Group Nodes
        if isinstance(item, GroupItem):
            group_label = getattr(item, "label", "").lower()
            if any(
                k in group_label for k in ["note", "warning", "tip", "admonition"]
            ):
                note_kind = (
                    NoteType.WARNING
                    if "warning" in group_label
                    else NoteType.INFO
                )
                group_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=Note(type="note", note_type=note_kind, text=StyledText()),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label),
                )
                seq_counter += 1
                docling_to_node_id[item_id] = group_node.id
                all_nodes.append(group_node)
            else:
                docling_to_node_id[item_id] = parent_id
            continue

        # Map Content Leaf Nodes
        node_content, node_level = map_docling_item_to_canonical(
            item, url, parent_id
        )

        if node_content:
            new_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=node_content,
                level=node_level,
                seq=seq_counter,
                source=SourceLocation(
                    file=url, element_ref=getattr(item, "label", "docling_node")
                ),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = new_node.id
            all_nodes.append(new_node)

    return all_nodes


# =====================================================================
# SCRAPER INTEGRATION
# =====================================================================


async def scrape_page_to_nodes(page: Page, url: str) -> list[DocumentNode]:
    """Navigates, runs DOM transformations, and passes cleaned HTML to Docling."""
    _LOG.info("Scraping canonical nodes from: %s", url)

    config = ScraperConfig()
    extractor = PageExtractor(config)

    await page.goto(url, wait_until="networkidle", timeout=config.timeout_ms)

    await extractor.hydrate_lazy_images(page)
    raw_article = await extractor.extract_clean_article(page)
    cleaned_html = extractor.wrap_in_document_template(raw_article)

    return await asyncio.to_thread(convert_docling_to_nodes, cleaned_html, url)


# =====================================================================
# MAIN PIPELINE
# =====================================================================


async def scrape_url_to_canonical_document(
    url: str,
    walk_child_pages: bool = False,
    partition_config: Optional[PartitionConfig] = None,
) -> DocumentEnvelope:
    """
    Scrapes a URL and partitions the extracted hierarchy into a generalized DocumentEnvelope.
    """
    partition_config = partition_config or PartitionConfig()
    partitioner = DocumentTreePartitioner(partition_config)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--ignore-certificate-errors"])
        try:
            page = await browser.new_page()
            site_title = urlparse(url).netloc or "Documentation"

            # ---------------------------------------------------------
            # 1. Single Page Mode
            # ---------------------------------------------------------
            if not walk_child_pages:
                nodes = await scrape_page_to_nodes(page, url)
                _LOG.debug("Single-page scrape: %s nodes=%d", url, len(nodes))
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
                    nodes.insert(1, single_toc)

                doc = CanonicalDocument(
                    id=_source_doc_id(url),
                    source=url,
                    title=site_title,
                    metadata=DocumentMetadata(title=site_title, file_type="web_scrape"),
                    nodes=nodes,
                )
                doc.rebuild_index()

                _LOG.debug(
                    "Single-page parse complete: source=%s nodes=%d",
                    url,
                    len(doc.nodes),
                )

                return DocumentEnvelope(
                    envelope_id=uuid.uuid4(),
                    source_url_or_path=url,
                    documents=[doc],
                )

            # ---------------------------------------------------------
            # 2. Universal Navigation Discovery
            # ---------------------------------------------------------
            tree = await discover_universal_structure(page, url)
            _LOG.debug("Navigation discovery complete for %s", url)

            # ---------------------------------------------------------
            # 3. Resolve Book Specifications via Partition Strategy
            # ---------------------------------------------------------
            partition_specs = partitioner.partition_tree(tree, site_title)
            _LOG.debug(
                "Partitioning complete: %d spec(s) for %s",
                len(partition_specs),
                url,
            )

            # ---------------------------------------------------------
            # 4. Scrape & Build Canonical Documents
            # ---------------------------------------------------------
            semaphore = asyncio.Semaphore(4)

            async def scrape_single_item(item_url: str) -> List[DocumentNode]:
                async with semaphore:
                    ctx_page = await browser.new_page()
                    try:
                        return await scrape_page_to_nodes(ctx_page, item_url)
                    except Exception as e:
                        _LOG.warning("Failed to extract nodes from %s: %s", item_url, e)
                        return []
                    finally:
                        await ctx_page.close()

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

                book_source_url = spec.pages[0]["url"] if spec.pages else url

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

                if len(book_nodes) > partition_config.max_nodes_per_book:
                    _LOG.info("Book '%s' exceeded max node threshold (%d nodes). Splitting...", spec.title, len(book_nodes))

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

            return DocumentEnvelope(
                envelope_id=uuid.uuid4(),
                source_url_or_path=url,
                documents=canonical_documents,
            )

        finally:
            await browser.close()



def convert_docling_to_nodes(html_content: str, url: str, slug: str = "debug") -> list[DocumentNode]:
    """Parses rendered HTML string using Docling and maps AST hierarchy to DocumentNodes."""

    result = _DOCLING_CONVERTER.convert_string(content=html_content, format=InputFormat.HTML)
    doc = result.document

    # ------------------------------------------------------------------
    # DEBUG 2: Dump Docling AST Items
    # ------------------------------------------------------------------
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
    _LOG.debug("Saved Docling AST dump to: %s", ast_debug_file)

    # Continue normal mapping logic...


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
    all_nodes: list[DocumentNode] = [page_root]
    seq_counter = 1

    heading_map = {
        "section_header": HeadingLevel.SECTION,
        "title": HeadingLevel.CHAPTER,
        "subtitle": HeadingLevel.SUBSECTION,
    }

    print("=== DOCLING DOCUMENT TREE ===")
    for item, level in doc.iterate_items():
        indent = "  " * level
        print_deep_docling_node(item, level)


    # 1. Collect all node $refs that belong to any table structure
    table_owned_refs: set[str] = set()

    for item, _level in doc.iterate_items():
        if isinstance(item, TableItem):
            # Add table's own self_ref
            if hasattr(item, "self_ref"):
                table_owned_refs.add(str(item.self_ref))

            # Recursively/Iteratively collect children from groups, cells, and grid
            # Add group refs attached to table children
            for child_ref in getattr(item, "children", []):
                target = getattr(child_ref, "cref", None) or getattr(child_ref, "$ref", None) or str(child_ref)
                if target:
                    table_owned_refs.add(str(target))

    # 2. Main processing loop
    for item, _level in doc.iterate_items():
        self_ref_str = str(getattr(item, "self_ref", ""))
        parent_ref = getattr(item, "parent", None)
        parent_target_str = str(getattr(parent_ref, "cref", "") or getattr(parent_ref, "$ref", "") or "")

        # SKIP: If item or its parent belongs to a table structure
        if self_ref_str in table_owned_refs or parent_target_str in table_owned_refs:
            # Register child groups into table_owned_refs dynamically if encountered
            for child_ref in getattr(item, "children", []):
                target = getattr(child_ref, "cref", None) or getattr(child_ref, "$ref", None) or str(child_ref)
                if target:
                    table_owned_refs.add(str(target))

            if isinstance(item, TextItem):
                continue  # Skip converting table-owned text into standalone Paragraphs

        item_id = id(item)

        # 1. Parent resolution
        parent_id = page_root.id
        if hasattr(item, "parent") and item.parent:
            parent_item_id = id(item.parent)
            if parent_item_id in docling_to_node_id:
                parent_id = docling_to_node_id[parent_item_id]

        # 2. Structural Containers (GroupItem: Callouts, Notes, Lists)
        if isinstance(item, GroupItem):
            raw_label = getattr(item, "label", "") or getattr(item, "name", "") or ""
            group_label = str(raw_label).lower()

            # Check for Callout / Note Containers
            if any(k in group_label for k in ["note", "warning", "tip", "admonition", "callout", "aside"]):
                note_kind = NoteType.WARNING if "warning" in group_label else NoteType.INFO
                group_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=Note(type="note", note_type=note_kind, text=StyledText()),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label),
                )
                seq_counter += 1
                docling_to_node_id[item_id] = group_node.id
                all_nodes.append(group_node)
                continue

            # Check for List Containers (e.g., #/groups/17)
            elif "list" in group_label or group_label in ["unordered_list", "ordered_list"]:
                list_style_type = (
                    ListStyle.NUMBERED
                    if any(k in group_label for k in ["ordered", "ol", "numbered"])
                    else ListStyle.BULLET
                )

                list_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=ListBlock(type="list", style=list_style_type, items=[]),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label),
                )
                seq_counter += 1

                # Register list_node ID so child ListItems attach here
                docling_to_node_id[item_id] = list_node.id
                all_nodes.append(list_node)
                continue
            else:
                # Non-semantic structural wrapper: pass parent through
                docling_to_node_id[item_id] = parent_id
                continue

        node_content: ContentBlock | None = None
        node_level = 0

        # 3. Headings
        # 3. Headings (With Style Preservation)
        if hasattr(item, "label") and item.label in ["title", "section_header", "subtitle"]:
            node_level = heading_map.get(item.label, HeadingLevel.SECTION)
            styled_txt = _build_styled_text(item)
            node_content = Heading(
                type="heading",
                level=node_level,
                text=styled_txt,
            )

        # 4. List Containers and List Items
        elif isinstance(item, GroupItem):
            raw_label = getattr(item, "label", "") or getattr(item, "name", "") or ""
            group_label = str(raw_label).lower()

            # A. Check for Callouts / Admonitions
            if any(k in group_label for k in ["note", "warning", "tip", "admonition", "callout", "aside"]):
                note_kind = NoteType.WARNING if "warning" in group_label else NoteType.INFO
                group_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=Note(type="note", note_type=note_kind, text=StyledText()),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label),
                )
                seq_counter += 1
                docling_to_node_id[item_id] = group_node.id
                all_nodes.append(group_node)
                continue

            # B. Check for List Containers
            elif "list" in group_label:
                list_style_type = (
                    ListStyle.NUMBERED
                    if any(k in group_label for k in ["ordered", "ol", "numbered"])
                    else ListStyle.BULLET
                )

                # Instantiate a ListBlock node with an empty items list
                list_node = DocumentNode(
                    id=uuid.uuid4(),
                    parent_id=parent_id,
                    content=ListBlock(type="list", style=list_style_type, items=[]),
                    seq=seq_counter,
                    source=SourceLocation(file=url, element_ref=group_label),
                )
                seq_counter += 1

                # Store the DocumentNode reference so children can append list items to content.items
                docling_to_node_id[item_id] = list_node.id
                all_nodes.append(list_node)
                continue
            else:
                docling_to_node_id[item_id] = parent_id
                continue

        # 5. Figures & Pictures
        elif isinstance(item, PictureItem):
            img_uri = ""
            if hasattr(item, "image") and item.image and hasattr(item.image, "uri"):
                img_uri = str(item.image.uri)
            elif hasattr(item, "uri"):
                img_uri = getattr(item, "uri", "")

            caption_txt = getattr(item, "caption", "") or getattr(item, "text", "") or ""

            node_content = Figure(
                type="figure",
                image_uri=img_uri,
                caption_text=caption_txt,
                alt_text=caption_txt,
            )

        # 6. Paragraphs, Links, and List Items
        # 3. Text Items & List Items (Docling's ListItem inherits from TextItem)
        if isinstance(item, TextItem):
            text_str = item.text.strip() if hasattr(item, "text") and item.text else ""
            item_label = str(getattr(item, "label", "")).lower()
            is_list_item = type(item).__name__ == "ListItem" or item_label == "list_item"

            # Check if parent is a registered ListBlock node
            parent_node = next((n for n in all_nodes if n.id == parent_id), None)
            is_parent_list = parent_node and isinstance(parent_node.content, ListBlock)

            # CASE A: Directly encountering a List Item or child under a ListBlock
            if is_list_item or is_parent_list:
                # Target the nearest ListBlock (walk up if nested inside sub-groups like #/groups/18)
                target_list_node = parent_node
                while target_list_node and not isinstance(target_list_node.content, ListBlock):
                    target_parent_id = target_list_node.parent_id
                    target_list_node = next((n for n in all_nodes if n.id == target_parent_id), None)

                if target_list_node and isinstance(target_list_node.content, ListBlock):
                    # Handle empty parent ListItem that has child TextItems (#/texts/77 -> #/groups/18)
                    if not text_str and hasattr(item, "children") and item.children:
                        docling_to_node_id[item_id] = target_list_node.id
                        continue

                    styled_txt = _build_styled_text(item)

                    if text_str:
                        target_list_node.content.items.append(
                            ListItem(
                                text=styled_txt,
                                checked=getattr(item, "checked", None),
                            )
                        )

                    docling_to_node_id[item_id] = target_list_node.id
                    continue

            # Skip unhandled text without content
            if not text_str:
                continue

            # CASE B: Standalone Links vs Regular Paragraphs
            styled_txt = _build_styled_text(item)
            if len(styled_txt.runs) == 1 and styled_txt.runs[0].link_target:
                node_content = Link(
                    type="link",
                    link_type="external",
                    text=styled_txt,
                    url=styled_txt.runs[0].link_target,
                )
            else:
                node_content = Paragraph(
                    type="paragraph",
                    text=styled_txt,
                )

        # 7. Code Blocks
        elif isinstance(item, CodeItem):
            code_text = getattr(item, "text", "")
            lang = getattr(item, "code_language", "") or ""
            node_content = CodeBlock(
                type="code_block",
                code=code_text,
                language=lang,
            )

        # 8. Tables (Cell-Level Inline Styling Preserved)
        elif isinstance(item, TableItem):
            rows: list[TableRow] = []
            headers: list[str] = []

            if hasattr(item, "data") and item.data:
                cells_matrix = getattr(item.data, "grid", None) or getattr(item.data, "table_cells", [])

                for row_idx, row_cells in enumerate(cells_matrix):
                    canonical_cells: list[CanTableCell] = []
                    is_header_row = (row_idx == 0)

                    for cell in row_cells:
                        is_cell_header = (
                                getattr(cell, "column_header", False)
                                or getattr(cell, "row_header", False)
                                or is_header_row
                        )

                        # Extract cell styled text runs if annotations exist on cell
                        if hasattr(cell, "annotations") and cell.annotations:
                            cell_runs = _build_styled_text(cell).runs
                        else:
                            cell_str = cell.text.strip() if hasattr(cell, "text") and cell.text else ""
                            cell_runs = [TextRun(text=cell_str)]

                        cell_title = "".join(r.text for r in cell_runs)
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

            node_content = TableBlock(
                type="table",
                rows=rows,
                headers=headers,
                caption=getattr(item, "caption", "") or "",
                column_count=getattr(item.data, "num_cols", len(headers)) if hasattr(item, "data") else len(headers),
                row_count=len(rows),
            )

        # Register non-container node
        if node_content:
            new_node = DocumentNode(
                id=uuid.uuid4(),
                parent_id=parent_id,
                content=node_content,
                level=node_level,
                seq=seq_counter,
                source=SourceLocation(
                    file=url, element_ref=getattr(item, "label", "docling_node")
                ),
            )
            seq_counter += 1
            docling_to_node_id[item_id] = new_node.id
            all_nodes.append(new_node)

    return all_nodes