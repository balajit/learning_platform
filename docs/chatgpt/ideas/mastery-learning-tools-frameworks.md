# Master-it: Frameworks and Tools for Mastery Learning

## Context

Master-it's goal is durable mastery through encoding, consolidation, retrieval, schemas, chunking, transfer, abstraction, and metacognition. The existing platform has a React + TypeScript frontend and a FastAPI-based learning-platform backend. Prefer composable libraries and services over replacing the platform with a complete LMS.

## Recommended tools by mastery dimension

| Dimension / technique | Candidate tools/frameworks | Fit and intended use |
|---|---|---|
| Understanding: concept maps | React Flow; Cytoscape.js | React Flow for editable node/edge concept maps; Cytoscape.js for larger knowledge graphs and graph analysis |
| Understanding: examples, analogies, dual coding | H5P; Mermaid; React Flow; custom React visuals | H5P for interactive authored content; Mermaid for authored diagrams; React components for tailored visuals |
| Understanding: elaborative interrogation | LangGraph + LLM; structured prompts | Generate why/how/what-if question sequences and request clarification |
| Remembering: active recall and flashcards | Native question UI; H5P; Anki FSRS algorithm / ts-fsrs / py-fsrs | Keep learner experience native; use FSRS scheduling logic rather than copying Anki's full application |
| Remembering: spaced repetition | FSRS implementations (TypeScript ts-fsrs; Python py-fsrs) | Calculate review intervals from learner review history |
| Remembering: cumulative review | Native mastery engine; concept-tagged question bank | Select due items across lessons and track delayed retention separately from immediate scores |
| Reasoning: prediction and generation | Native interactive questions; H5P; PrairieLearn | Require an attempt before revealing a solution; support prediction, explanation, and feedback |
| Reasoning: error analysis | Native response taxonomy + LangGraph/LLM workflow | Classify misconceptions and choose targeted follow-ups; keep answer keys and rubrics authoritative |
| Reasoning: Socratic questioning | LangGraph; LLM API; LangSmith | Stateful tutor flow with learner context, checkpoints, and explicit stop/reveal policies |
| Applying: problem-based learning | H5P Branching Scenario; PrairieLearn; custom case-study activities | Branching decisions for scenarios; randomized/autograded problems for technical subjects |
| Applying: interleaving and varied practice | Native item bank + concept/skill tagging; adaptive selection service | Select across related skills and formats rather than randomly mixing questions |
| Applying: projects and practical assignments | Git-based submissions; sandboxed code execution; Jupyter/JupyterLite | Authentic artifacts, coding, experimentation, and project milestones; isolate untrusted code |
| Mastering: transfer and unfamiliar problems | Scenario bank + reviewed item bank; PrairieLearn | Assess application to novel contexts; validate generated items before using them as mastery evidence |
| Mastering: reverse engineering | Code runner; Jupyter; interactive diagrams; PrairieLearn | Ask learners to explain, trace, debug, reconstruct, or modify a working example |
| Self-improvement: reflection and confidence | Native reflection forms and confidence ratings | Record confidence alongside correctness and prompt reflection |
| Self-improvement: deliberate/adaptive practice | Native mastery model and recommendation engine | Target weak subskills and adapt challenge based on evidence |
| Self-improvement: cumulative progress | Native analytics; xAPI or Caliper event model | Track activity and outcomes over time, including retention, transfer, and calibration |

## Shortlist: what each tool is best at

### H5P
- Interactive content authoring framework.
- Types include flashcards, question sets, interactive video, course presentations, drag-and-drop, and branching scenarios.
- Best role: optional authoring/rendering layer for reusable activities.
- Caution: it is not the complete adaptive mastery engine or spaced-repetition scheduler.

### FSRS
- Open spaced-repetition scheduling algorithm.
- TypeScript implementation: ts-fsrs; Python implementation: py-fsrs.
- Best role: calculate review intervals from learner review history.
- Caution: a due date or card rating is not proof of topic mastery.

### LangGraph
- Stateful graph-based orchestration for multi-step AI workflows.
- Best role: Socratic tutor, explanation feedback, misconception follow-up, and personalized activity orchestration.
- Caution: AI-generated feedback and mastery decisions need evaluation, constraints, and auditable evidence.

### React Flow
- React library for node-based editors and interactive diagrams.
- Best role: student concept maps, dependency maps, and visual lesson structures.
- Caution: supplies interaction UI, not the underlying pedagogical graph or content.

### Cytoscape.js
- Interactive graph visualization and graph-analysis library.
- Best role: larger knowledge graphs, prerequisite networks, and graph exploration.
- Choose React Flow for editable authoring; choose Cytoscape.js when graph analysis and larger networks matter.

### PrairieLearn
- Problem-driven homework and assessment platform with randomized questions, partial credit, and code execution/grading.
- Best role: reference implementation or specialist assessment service for programming, mathematics, and technical exercises.
- Caution: evaluate operational and security costs before embedding or adopting it as a service.

### JupyterLite
- Browser-based Jupyter environment with Python kernels and interactive visualizations.
- Best role: exploratory exercises, coding demonstrations, data analysis, and learner experimentation.
- Caution: browser execution has package and capability limits; it is not a substitute for a secure server-side grader.

### 1EdTech QTI, LTI, Caliper; xAPI
- QTI: portable assessment items and tests.
- LTI: integration and launch interoperability with external learning tools.
- Caliper and xAPI: structured learning activity data.
- Best role: interoperability and future integration; these are standards, not turnkey learning algorithms.

### Moodle / Open edX
- Full learning-management platforms with question banks, course activities, competency or assessment capabilities, and extension models.
- Best role: reference architectures, content import/export targets, or integrations if institutional LMS interoperability becomes a requirement.
- Recommendation: do not replace master-it's current application with either solely to obtain mastery features.

## Suggested architecture for the existing platform

1. **Content model:** topic -> concept -> learning objective -> skill -> activity/question.
2. **Activity engine:** reusable activity types such as recall, explain, compare, predict, debug, apply, reflect, and create.
3. **Evidence service:** persist attempts, correctness, partial credit, hints, confidence, error categories, rubric evidence, and timestamps.
4. **Mastery service:** estimate concept/skill proficiency from repeated evidence, including delayed checks and transfer tasks.
5. **Scheduling service:** use FSRS for item-level review scheduling; keep topic mastery estimation separate.
6. **Recommendation service:** choose the next activity based on gaps, prerequisites, due reviews, and learning objectives.
7. **AI tutor workflow:** use LangGraph for controlled multi-step tutoring and feedback, not as the authoritative source of scores.
8. **Visualization layer:** use React Flow for editable concept maps; evaluate Cytoscape.js for large graph exploration.
9. **Analytics/interoperability:** start with a clean internal event schema; consider xAPI or Caliper when cross-system reporting is needed.

## Recommended implementation order

### P0 — Core mastery loop
- Native question/activity engine and concept tagging.
- Retrieval practice with explanatory feedback.
- FSRS-based review scheduling.
- Attempt/evidence tracking.
- Delayed cumulative review.

### P1 — Adaptive reasoning
- Confidence ratings.
- Error/misconception taxonomy.
- Mixed and varied practice selection.
- Socratic tutor workflow with evaluation and safeguards.

### P2 — Visual and practical learning
- React Flow concept maps.
- Interactive diagrams and examples.
- Coding/problem sandbox and Jupyter integration where appropriate.
- Branching scenarios and project rubrics.

### P3 — Ecosystem and analytics
- QTI import/export.
- LTI integration if external LMS launches are required.
- xAPI or Caliper event interoperability.
- Evaluate PrairieLearn as a specialist assessment service if in-house assessment authoring/grading becomes costly.

## Decision summary

| Need | First choice |
|---|---|
| Spaced repetition | FSRS (ts-fsrs / py-fsrs) |
| Interactive authored activities | H5P |
| AI Socratic tutor and feedback workflows | LangGraph |
| Editable concept maps | React Flow |
| Large knowledge graph visualization | Cytoscape.js |
| Technical randomized assessment | PrairieLearn |
| Browser-based coding and exploration | JupyterLite |
| Assessment portability | QTI |
| External learning-tool integration | LTI |
| Learning event interoperability | xAPI / Caliper |

## Important design cautions

- Keep item scheduling (FSRS) separate from topic/skill mastery estimation.
- A correct answer, confidence rating, activity completion, or AI judgment alone is insufficient mastery evidence.
- Require repeated performance, delayed retention checks, explanation, and transfer evidence.
- Use AI to generate candidate prompts and feedback, but validate assessment items and scoring rules.
- Run untrusted code in an isolated sandbox with strict CPU, memory, network, filesystem, and time limits.
- Review accessibility and licensing before adopting third-party content types or services.

## References

- H5P content types: https://h5p.com/content-types
- H5P branching scenarios: https://h5p.com/content-types/branching-scenario
- Anki spaced-repetition algorithms: https://faqs.ankiweb.net/what-spaced-repetition-algorithm
- FSRS implementations: https://github.com/open-spaced-repetition/awesome-fsrs
- LangGraph overview: https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/overview.mdx
- React Flow: https://reactflow.dev/
- Cytoscape.js: https://js.cytoscape.org/
- PrairieLearn: https://docs.prairielearn.com/
- PrairieLearn mastery-oriented homework: https://docs.prairielearn.com/assessment/configuration/
- JupyterLite: https://jupyterlite.readthedocs.io/en/stable/
- 1EdTech standards: https://www.1edtech.org/specifications
- QTI: https://www.1edtech.org/standards/qti
- xAPI specification: https://github.com/adlnet/xAPI-Spec
- Open edX exercises and tools: https://docs.openedx.org/en/latest/educators/concepts/exercise_tools/about_problems_exercises_tools.html
- Moodle competencies: https://docs.moodle.org/501/en/Competencies
