"""Standalone Driver Script to test scrape_url_to_canonical_document."""

# Standard Pytest sentinel to ignore this module for test collection
__test__ = False

# Custom sentinel for internal code generators / static analysis tools
__EXCLUDE_FROM_ANALYSIS__ = True

import asyncio
import json
import logging
import sys
from pathlib import Path


from learning_platform import DocumentEnvelope
# Import the main pipeline function and models
# Ensure your PYTHONPATH includes the project root directory
from learning_platform.models.document import TableOfContents
from learning_platform.stages.html_parser.playwright_bs_parser import (
    scrape_url_to_canonical_document,
)

# Configure logging to inspect execution details in real time
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
_LOG = logging.getLogger("standalone_test")


import html

def export_canonical_doc_to_html(canonical_doc, output_path: str = "rendered_output.html"):
    """Renders a CanonicalDocument into a standalone HTML file for visual comparison."""
    html_lines = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f"  <title>Extracted: {canonical_doc.source}</title>",
        "  <style>",
        "    body { font-family: system-ui, -apple-system, sans-serif; line-height: 1.6; max-width: 800px; margin: 2rem auto; padding: 0 1rem; color: #222; }",
        "    pre { background: #f4f4f4; padding: 1rem; border-radius: 6px; overflow-x: auto; }",
        "    table { border-collapse: collapse; width: 100%; margin: 1rem 0; }",
        "    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }",
        "    th { background-color: #f8f9fa; }",
        "    .node-meta { font-size: 0.75rem; color: #888; margin-top: 0.2rem; display: block; font-family: monospace; }",
        "  </style>",
        "</head>",
        "<body>",
        f"  <h1>Parsed Document</h1>",
        f"  <p><strong>Source URL:</strong> <a href='{canonical_doc.source}' target='_blank'>{canonical_doc.source}</a></p>",
        "  <hr/>"
    ]

    for node in canonical_doc.nodes:
        content = node.content
        block_type = getattr(content, "type", type(content).__name__)
        node_meta = f"<span class='node-meta'>[Node ID: {node.id} | Type: {block_type}]</span>"

        # 1. Render Headings
        if block_type in ["Heading", "heading"] or hasattr(content, "level"):
            level = getattr(content, "level", 2)
            text = getattr(content, "text", str(content))
            html_lines.append(f"  <h{level}>{html.escape(str(text))}</h{level}>{node_meta}")

        # 2. Render Text Blocks & Styled Text Runs
        elif hasattr(content, "text"):
            plain_text = getattr(content.text, "plain_text", str(content.text))
            runs = getattr(content.text, "runs", [])

            if runs:
                formatted_runs = []
                for run in runs:
                    t = html.escape(run.text)
                    style = getattr(run, "style", None)
                    if style and hasattr(style, "font"):
                        if getattr(style.font, "is_bold", False):
                            t = f"<strong>{t}</strong>"
                        if getattr(style.font, "is_italic", False):
                            t = f"<em>{t}</em>"
                    if getattr(run, "link_target", None):
                        t = f"<a href='{run.link_target}' target='_blank'>{t}</a>"
                    formatted_runs.append(t)
                paragraph_html = "".join(formatted_runs)
            else:
                paragraph_html = html.escape(plain_text)

            html_lines.append(f"  <p>{paragraph_html}</p>{node_meta}")

        # 3. Render Code Blocks
        elif block_type in ["CodeBlock", "code_block"] or hasattr(content, "code"):
            code_text = getattr(content, "code", getattr(content, "text", ""))
            html_lines.append(f"  <pre><code>{html.escape(str(code_text))}</code></pre>{node_meta}")

        # 4. Render Tables
        elif block_type in ["TableBlock", "table"] or hasattr(content, "rows"):
            html_lines.append("  <table>")
            for row in getattr(content, "rows", []):
                html_lines.append("    <tr>")
                for cell in getattr(row, "cells", row):
                    cell_text = getattr(cell, "text", str(cell))
                    html_lines.append(f"      <td>{html.escape(str(cell_text))}</td>")
                html_lines.append("    </tr>")
            html_lines.append("  </table>")
            html_lines.append(node_meta)

        # Fallback for generic nodes
        else:
            html_lines.append(f"  <div>{html.escape(str(content))}</div>{node_meta}")

    html_lines.extend(["</body>", "</html>"])

    path = Path(output_path)
    path.write_text("\n".join(html_lines), encoding="utf-8")
    _LOG.info("Viewable HTML document saved to: %s", path.resolve())


async def main():
    # Target URL for testing (change to any doc/article page)
    test_url = "https://aws.plainenglish.io/building-a-production-rag-pipeline-with-bedrock-knowledge-bases-and-opensearch-serverless-e18f2069acc2"

    # Toggle single-page mode vs multi-page crawling
    walk_child_pages = False  # Set to True to test multi-page TOC & crawling

    _LOG.info("=== Starting Standalone Pipeline Test ===")
    _LOG.info("URL: %s", test_url)
    _LOG.info("Walk Child Pages: %s", walk_child_pages)

    try:
        # 1. Execute full scraper pipeline
        doc_envelope : DocumentEnvelope = await scrape_url_to_canonical_document(
            url=test_url,
            walk_child_pages=walk_child_pages,
        )

        if doc_envelope.documents is not None:
            for canonical_doc in doc_envelope.documents:

                # 2. Inspect Extracted Results
                print("\n" + "=" * 60)
                print("CANONICAL DOCUMENT SUMMARY")
                print("=" * 60)
                #print(f"Title       : {canonical_doc.title}")
                print(f"Source      : {canonical_doc.source}")
                print(f"Total Nodes : {len(canonical_doc.nodes)}")
                print(f"Node Map    : {len(canonical_doc.node_map)} indexed entries")
                print("=" * 60 + "\n")

                # 3. Print Extracted Table of Contents (if present)
                toc_nodes = [
                    node for node in canonical_doc.nodes if isinstance(node.content, TableOfContents)
                ]

                print(f"Found {len(toc_nodes)} Table of Contents block(s):")
                for idx, toc_node in enumerate(toc_nodes, 1):
                    toc_content: TableOfContents = toc_node.content
                    print(f"\n--- TOC #{idx} (Node ID: {toc_node.id}) ---")
                    for entry in toc_content.entries:
                        indent = "  " * entry.indent_level
                        print(f"{indent}- {entry.label} (Node Ref: {entry.node_id})")

                # 4. Preview sample content nodes
                print("\n" + "=" * 60)
                print("FIRST 5 CONTENT NODES PREVIEW")
                print("=" * 60)
                for i, node in enumerate(canonical_doc.nodes[:]):
                    block_type = getattr(node.content, "type", type(node.content).__name__)
                    print(f"[{i}] UUID: {node.id} | Parent: {node.parent_id} | Type: {block_type}")

        # 5. Optional: Dump full JSON model to disk for inspection
        #output_file = Path("test_output.json")
        #output_file.write_text(json.dumps(canonical_doc.model_dump(mode="json"), indent=2))
        #_LOG.info("Saved complete CanonicalDocument output to %s", output_file.resolve())
        # 5. Export viewable HTML document for visual comparison
        output_html = Path("/Users/rajani/workspace/apps/master-it-backend/debug_output/viewable_document.html")
        export_canonical_doc_to_html(canonical_doc, output_path=output_html)

        # Optional: Save JSON alongside HTML
        output_json = Path("test_output.json")
        output_json.write_text(json.dumps(canonical_doc.model_dump(mode="json"), indent=2))
        _LOG.info("Saved complete JSON output to %s", output_json.resolve())

    except Exception as e:
        _LOG.error("Test failed with exception:", exc_info=e)
        sys.exit(1)


if __name__ == "__main__": # pragma: no cover
    asyncio.run(main())
