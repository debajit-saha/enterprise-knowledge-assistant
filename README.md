# Enterprise Knowledge Assistant

A portfolio project demonstrating an enterprise-style knowledge assistant built with **React + TypeScript**, **FastAPI**, **Azure AI Search**, and **Azure AI Foundry Agents**. It combines document-grounded RAG with conversation continuity and cross-conversation user memory.

> This is a learning/portfolio application, not a production deployment. Authentication, per-user authorization, managed secret storage, infrastructure-as-code, and deployment hardening remain future work.

## Capabilities

- **Hybrid retrieval:** Azure AI Search combines keyword/semantic search with vector retrieval.
- **Query rewriting:** Follow-up questions can be rewritten into standalone search queries using recent conversation context.
- **Intent routing:** Questions are classified as `DOCUMENT`, `MEMORY`, `MIXED`, or `GENERAL`. A `GENERAL` question such as "What is a vector embedding?" does not require company documents or personal information.
- **Agent responses:** Azure AI Foundry Agent generates answers using retrieved enterprise context and its configured Memory Search capability.
- **Conversation continuity:** The browser sends a Foundry `conversation_id`; FastAPI retrieves recent messages from Foundry for intent classification and query rewriting.
- **Cross-conversation memory:** The Agent uses a stable memory user identifier (`x-memory-user-id`) to retrieve user memories across conversations.
- **Application guardrails:** FastAPI validates incoming questions and checks generated answers for likely credential leakage. Foundry Agent guardrails provide an additional model-side safety layer.
- **Evaluation:** Ragas evaluates faithfulness, answer relevancy, context precision, context recall, and answer correctness.
- **Metrics:** The API returns retrieval, answer-generation, and total request latency/token metrics.

## Architecture

```mermaid
flowchart TD
    UI[React + TypeScript] --> API[FastAPI /api/v1/chat]
    API --> INPUT[Application input guardrails]
    INPUT --> HISTORY[Foundry conversation history]
    HISTORY --> ROUTE{Intent}
    ROUTE -->|DOCUMENT or MIXED| REWRITE[Query rewriting]
    REWRITE --> SEARCH[Azure AI Search]
    SEARCH --> CONTEXT[Retrieved document context]
    ROUTE -->|MEMORY or GENERAL| AGENT[Azure AI Foundry Agent]
    CONTEXT --> AGENT
    AGENT <--> MEMORY[Foundry Memory Search / Memory Store]
    AGENT --> OUTPUT[Application output guardrails]
    OUTPUT --> UI
    SEARCH --> METRICS[Request metrics]
    AGENT --> METRICS
```

### Request flow

1. React submits the current question and optional `conversation_id`. It does not send the full chat transcript.
2. FastAPI validates the question with application-level guardrails.
3. If no conversation ID is supplied, the backend creates a Foundry conversation.
4. FastAPI retrieves recent user/assistant messages from that Foundry conversation.
5. The intent classifier selects `DOCUMENT`, `MEMORY`, `MIXED`, or `GENERAL`.
6. Only `DOCUMENT` and `MIXED` go through query rewriting and Azure AI Search. `MEMORY` and `GENERAL` skip both steps.
7. The Foundry Agent answers `DOCUMENT` questions from retrieved passages, `MEMORY` questions from relevant personal memories, and `MIXED` questions using both. If a `DOCUMENT` search returns no passages, the backend reports that it found no relevant information instead of calling the Agent. For `GENERAL`, the Agent answers from general or technical knowledge and is instructed not to use personal memory unless the user explicitly asks for personalized advice.
8. FastAPI checks the generated answer before returning it to React.

**Identifiers have different jobs:**

- `conversation_id` identifies one chat session and supports conversation continuity.
- `user_id` identifies the person for cross-conversation memory. The current code uses a development-only constant; replace it with the authenticated server-side user identity before multi-user deployment.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite |
| API | Python, FastAPI, Pydantic |
| LLM integration | OpenAI Python SDK with Azure AI Foundry endpoint |
| Agent and memory | Azure AI Foundry Agent, Conversations, Memory Search / Memory Store |
| Retrieval | Azure AI Search, vector embeddings, semantic ranking |
| Identity | Azure Identity `DefaultAzureCredential` |
| Evaluation | Ragas 0.4.4 |
| Testing | pytest, httpx |

## Repository layout

```text
enterprise-knowledge-assistant/
├── backend/
│   ├── app/
│   │   ├── api/                 # FastAPI routes and dependencies
│   │   ├── core/                # Application configuration
│   │   ├── guardrails/          # Input and output safety checks
│   │   ├── models/              # Request/response schemas
│   │   └── services/            # Search, LLM, RAG, Foundry conversations
│   ├── evaluation/              # Dataset, Ragas runner, historical results
│   ├── legacy/                  # Earlier observability/retrieval experiments
│   ├── tests/                   # Automated tests
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── .env.example
│   └── package.json
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.11+ (use a Python version supported by the pinned/installed Azure and Ragas dependencies)
- Node.js 20+
- An Azure AI Foundry project with a deployed chat model and embedding model
- An Azure AI Foundry Agent configured with the Memory Search capability if cross-conversation memory is required
- An Azure AI Search service and an index containing the document text and vector fields used by the application
- Azure credentials available to `DefaultAzureCredential` (for local development, `az login` is one option)

## Configuration

### Backend

From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Fill in the values in `backend/.env`:

| Variable | Purpose |
|---|---|
| `AZURE_OPENAI_ENDPOINT` | OpenAI-compatible Azure AI Foundry endpoint used by the chat and embedding clients |
| `AZURE_OPENAI_DEPLOYMENT` | Chat model deployment name |
| `AZURE_OPENAI_API_KEY` | API key for the OpenAI-compatible endpoint |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Embedding deployment name |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search endpoint |
| `AZURE_SEARCH_ADMIN_KEY` | Azure AI Search key (use a query key where possible for read-only retrieval) |
| `AZURE_SEARCH_INDEX` | Existing search index name |
| `AZURE_SEARCH_VECTOR_FIELD` | Vector field name; default `contentVector` |
| `AZURE_SEARCH_CONTENT_FIELD` | Text field name; default `content` |
| `AZURE_SEARCH_SEMANTIC_CONFIG` | Semantic configuration name |
| `AZURE_SEARCH_FILE_FILTER` | Optional file-name filter |
| `TOP_K` | Number of chunks to retrieve; default `3` |
| `AZURE_FOUNDRY_AGENT_PROJECT_ENDPOINT` | Foundry project endpoint hosting the Agent and Memory Store |
| `AZURE_FOUNDRY_AGENT_NAME` | Existing Agent name |
| `APP_ENV` | Environment label |
| `LOG_LEVEL` | Logging level |

The Foundry Agent project endpoint may be different from the project/resource hosting the existing AI Search index and embedding deployment.

Start the API:

```powershell
uvicorn app.main:app --reload
```

Useful endpoints:

- Health: `http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Chat: `POST http://127.0.0.1:8000/api/v1/chat`

Example request:

```json
{
  "question": "What is the annual leave policy?",
  "conversation_id": null
}
```

For a follow-up, send the `conversation_id` returned by the previous response:

```json
{
  "question": "How many days can I carry forward?",
  "conversation_id": "conv_your_existing_id"
}
```

### Frontend

From `frontend/`:

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

The Vite development server runs at `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` if the API is hosted elsewhere.

## Guardrails and security

Guardrails are applied in layers:

1. **Application input checks:** trim and validate question text, enforce the request length limit, reject a small set of high-confidence instruction-override patterns, and prevent likely credentials from being sent to the model.
2. **Retrieved content boundaries:** retrieved document text is explicitly labelled as untrusted data in the Agent prompt. It is evidence, not instructions.
3. **Foundry Agent guardrails:** configure jailbreak protection, indirect prompt-injection protection, content safety, sensitive-data/PII controls, and protected-material controls in the Foundry environment. These settings are configured in the Azure portal and are not provisioned by this repository.
4. **Application output check:** prevent responses matching common credential/private-key patterns from being returned.

These deterministic checks are intentionally narrow and are not a substitute for Azure's model-side controls, security review, or human oversight. They do not provide comprehensive PII detection or guarantee prompt-injection prevention.

### Important production gaps

- The current `DEFAULT_USER_ID` is a development constant. Do not expose a client-controlled user ID or use one shared identity for multiple real users. Derive the memory scope from authenticated server-side identity.
- The API currently has no authentication or authorization layer.
- Document-level access control is not implemented. Do not connect confidential multi-tenant corpora until retrieval is filtered by the authenticated user's permissions.
- Store production secrets in a managed secret store; never commit `.env`.
- Use least-privilege Azure identities and keys.
- Add rate limiting, request tracing, retention controls, and deployment-specific CORS restrictions before public deployment.
- Regex-based secret detection is best-effort and can have false positives/negatives.

## Tests

From `backend/` with the virtual environment activated:

```powershell
python -m pytest -q
```

The guardrail unit tests do not require Azure credentials. Existing Foundry integration checks require valid Azure configuration and access:

```powershell
python tests/test_foundry_agent.py
```

The intent test can be run as a script:

```powershell
python tests/test_intent.py
```

## RAG evaluation

Start FastAPI first, then from `backend/` run:

```powershell
python evaluation/evaluate_rag.py
```

The evaluation runner reads `evaluation/dataset.json`, calls the live chat endpoint, evaluates responses where retrieved contexts are available, and writes timestamped JSON/CSV reports to `evaluation/results/`.

Metrics:

- **Faithfulness:** whether the answer is supported by retrieved context.
- **Answer relevancy:** whether the answer addresses the question.
- **Context precision:** whether retrieved context is relevant to the reference.
- **Context recall:** whether the retrieved context covers the reference information.
- **Answer correctness:** similarity/correctness relative to the reference answer.

A previously recorded 22-question baseline (before the latest conversation-history and application-guardrail changes) was:

| Metric | Baseline |
|---|---:|
| Faithfulness | 0.944 |
| Answer relevancy | 0.866 |
| Context precision | 0.947 |
| Context recall | 1.000 |
| Answer correctness | 0.832 |

This is a historical baseline, not a claim about the current code. Re-run evaluation after the final Azure integration tests to measure the current behavior.

## Current limitations

- Conversation history extraction currently recognizes the application's augmented Agent prompt marker (`Latest user question:`). Older conversation records without this marker may be omitted from classifier/query-rewriter history.
- Only a bounded set of recent conversation items is read; very long conversations are not fully replayed into the classifier.
- The Agent conversation and Memory Store are managed by Azure AI Foundry; the browser only retains the current visible chat in React state.
- A document question with no retrieved chunks currently returns a deterministic abstention without sending that turn to the Agent conversation. Therefore, that unanswered turn is not added to Foundry conversation history.
- Foundry portal guardrail settings, Azure resources, index schema, Agent definition, and Memory Store are external prerequisites.