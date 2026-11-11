import logging
import os
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from learning_platform.core.logging_setup import init_logging
from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    Paragraph,
    StyledText,
    TextRun,
)
from learning_platform.stages.concept_extractor.agents.extractor_agent_factory import (
    ConceptPipelineFactory,
)
from learning_platform.stages.concept_extractor.llm_strategy import LlmConceptStrategy
from learning_platform.stages.concept_extractor.two_pass_concept_pipeline import (
    SSENodeReviewerPipeline,
)

init_logging()
logging.basicConfig(level=logging.INFO)
_logger: logging.Logger = logging.getLogger(__name__)

app = FastAPI(title="Concept Extractor Test Driver")
strategy = LlmConceptStrategy()

HTML_CONTENT = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Concept Extractor Driver</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 2rem; background: #f8f9fa; }
        .container { display: flex; gap: 1.5rem; max-width: 1400px; margin: 0 auto; }
        .panel { flex: 1; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        textarea { width: 100%; height: 180px; margin: 0.5rem 0; padding: 0.5rem; font-family: inherit; }
        button { background: #0066cc; color: white; border: none; padding: 0.75rem 1.5rem; border-radius: 4px; cursor: pointer; font-size: 1rem; }
        button:hover { background: #0052a3; }
        .concept-card { border-left: 4px solid #0066cc; background: #f0f4f8; padding: 0.75rem; margin-bottom: 0.75rem; border-radius: 0 4px 4px 0; }
        .concept-card.reviewed { border-left-color: #2b6cb0; background: #edf2f7; }
        .badge { display: inline-block; background: #e2e8f0; font-size: 0.75rem; padding: 0.2rem 0.5rem; border-radius: 4px; margin-left: 0.5rem; }
    </style>
</head>
<body>
    <h1>Concept Extractor & Reviewer Test Harness</h1>
    <div id="status" style="margin-bottom: 1rem; font-weight: bold; color: #2d3748;">Ready.</div>

    <div class="container">
        <!-- Input Panel -->
        <div class="panel">
            <h2>Input Document Pages</h2>
            <label><strong>Page 1 Content:</strong></label>
            <textarea id="page1" placeholder="Paste text for Page 1 here..."></textarea>

            <label><strong>Page 2 Content:</strong></label>
            <textarea id="page2" placeholder="Paste text for Page 2 here..."></textarea>

            <button type="button" onclick="runExtractionStream(event)">Extract & Review</button>
        </div>

        <!-- Pass 1 Column -->
        <div class="panel">
            <h2>Pass 1: Extracted Drafts</h2>
            <div id="pass1-results" style="margin-top: 1rem;"></div>
        </div>

        <!-- Pass 2 Column -->
        <div class="panel">
            <h2>Pass 2: Audited Concepts</h2>
            <div id="pass2-results" style="margin-top: 1rem;"></div>
        </div>
    </div>

    <script>
    function createConceptCard(c, isReviewed) {
        const card = document.createElement('div');
        card.className = isReviewed ? 'concept-card reviewed' : 'concept-card';
        const descriptionText = c.description || (c.metadata && c.metadata.description) || 'null (no description)';

        card.innerHTML = '<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.4rem;">' +
            '<strong>' + c.name + '</strong>' +
            '<div><span class="badge" style="text-transform: uppercase;">' + (c.category || 'general') + '</span></div>' +
            '</div>' +
            '<div style="font-size: 0.9rem; color: #2d3748; margin: 0.5rem 0; line-height: 1.4;">' +
            descriptionText +
            '</div>';
        return card;
    }

    async function runExtractionStream(event) {
        if (event) event.preventDefault();
        console.log("Extraction initiated.");

        const status = document.getElementById('status');
        const pass1Container = document.getElementById('pass1-results');
        const pass2Container = document.getElementById('pass2-results');

        const text1 = document.getElementById('page1').value.trim();
        const text2 = document.getElementById('page2').value.trim();

        if (!text1 && !text2) {
            status.innerText = 'Error: Please paste text into at least Page 1 or Page 2.';
            status.style.color = '#c53030';
            return;
        }

        status.style.color = '#2d3748';
        status.innerText = 'Initializing stream extraction...';
        pass1Container.innerHTML = '';
        pass2Container.innerHTML = '';

        const payload = {
            pages: [
                { page_number: 1, text: text1 },
                { page_number: 2, text: text2 }
            ].filter(p => p.text !== '')
        };

        try {
            const response = await fetch('/api/extract-stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({ detail: response.statusText }));
                throw new Error('Server Error (' + response.status + '): ' + (errorData.detail || response.statusText));
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const frames = buffer.split('\n\n');
                buffer = frames.pop();

                for (const frame of frames) {
                    if (!frame.trim() || frame.startsWith(':')) continue;

                    const lines = frame.split('\n');
                    let eventType = 'message';
                    let dataStr = '';

                    for (const line of lines) {
                        if (line.startsWith('event: ')) eventType = line.slice(7).trim();
                        if (line.startsWith('data: ')) dataStr = line.slice(6).trim();
                    }

                    if (!dataStr) continue;
                    const data = JSON.parse(dataStr);

                    if (eventType === 'status') {
                        status.innerText = data.message;
                    } else if (eventType === 'pass_1_concepts') {
                        data.concepts.forEach(c => pass1Container.appendChild(createConceptCard(c, false)));
                    } else if (eventType === 'reviewed_concept' || eventType === 'reviewed_concepts') {
                        const conceptsList = data.concepts ? data.concepts : [data.concept];
                        conceptsList.forEach(c => pass2Container.appendChild(createConceptCard(c, true)));
                    } else if (eventType === 'complete') {
                        status.innerText = 'Pipeline Complete! Processed ' + data.total + ' concepts.';
                    }
                }
            }
        } catch (err) {
            console.error("Stream extraction failed:", err);
            status.innerText = 'Error: ' + err.message;
            status.style.color = '#c53030';
        }
    }
    </script>
</body>
</html>
"""


class PageInput(BaseModel):
    page_number: int
    text: str


class ExtractionRequest(BaseModel):
    pages: list[PageInput]


def build_canonical_document(payload: ExtractionRequest) -> CanonicalDocument:
    nodes = []

    for idx, page in enumerate(payload.pages):
        paragraph_content = Paragraph(text=StyledText(runs=[TextRun(text=page.text)]))

        node = DocumentNode(
            id=uuid.uuid4(),
            page=page.page_number,
            seq=idx + 1,
            content=paragraph_content,
        )
        nodes.append(node)

    doc = CanonicalDocument(
        id=uuid.uuid4(),
        source="web_test_harness",
        nodes=nodes,
    )
    doc.rebuild_index()
    return doc


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    return HTMLResponse(
        content=HTML_CONTENT,
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@app.post("/api/extract")
async def extract_concepts(payload: ExtractionRequest):
    doc = build_canonical_document(payload)

    try:
        concepts = await run_in_threadpool(
            strategy.extract,
            doc,
            [],
            [],
        )
        return {"status": "success", "concepts": [c.model_dump(mode="json") for c in concepts]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/extract-stream")
async def extract_concepts_stream(payload: ExtractionRequest):
    _logger.info("Starting to extract concepts stream")
    extractor_agent, reviewer_agent = ConceptPipelineFactory.create_pipeline_agents()
    _logger.info(f"extractor_agent: {extractor_agent}")

    pipeline = SSENodeReviewerPipeline(
        extractor_strategy=extractor_agent,
        reviewer_agent=reviewer_agent,
        batch_size=3,
        batch_timeout_seconds=10.0,
    )

    doc = build_canonical_document(payload)

    return StreamingResponse(
        pipeline.run_sse(doc=doc),
        media_type="text/event-stream",
    )


if __name__ == "__main__":
    module_name = Path(__file__).stem
    uvicorn.run(
        f"{module_name}:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        reload_dirs=["learning_platform/stages", "learning_platform/models"],
    )