
import os
import time
import json
import logging

from dotenv import load_dotenv
from openai import OpenAI

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery


# ==========================================
# 1. Load configuration
# ==========================================

load_dotenv()

SEARCH_ENDPOINT = os.environ["AZURE_SEARCH_ENDPOINT"]
SEARCH_KEY = os.environ["AZURE_SEARCH_ADMIN_KEY"]
INDEX_NAME = os.environ["AZURE_SEARCH_INDEX"]

OPENAI_ENDPOINT = os.environ["AZURE_OPENAI_ENDPOINT"]
OPENAI_API_KEY = os.environ["AZURE_OPENAI_API_KEY"]

EMBEDDING_DEPLOYMENT = os.environ[
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
]

CHAT_DEPLOYMENT = os.environ["AZURE_OPENAI_DEPLOYMENT"]

VECTOR_FIELD = os.getenv(
    "AZURE_SEARCH_VECTOR_FIELD", "contentVector"
)

CONTENT_FIELD = os.getenv(
    "AZURE_SEARCH_CONTENT_FIELD", "content"
)

SEMANTIC_CONFIG = os.getenv(
    "AZURE_SEARCH_SEMANTIC_CONFIG",
    "handbook-semantic-config"
)

TOP_K = int(os.getenv("TOP_K", "3"))

FILE_NAME = os.getenv(
    "AZURE_SEARCH_FILE_FILTER",
    "employee_handbook.pdf"
)


# ==========================================
# 2. Initialize Azure clients
# ==========================================

search_client = SearchClient(
    endpoint=SEARCH_ENDPOINT,
    index_name=INDEX_NAME,
    credential=AzureKeyCredential(SEARCH_KEY)
)

openai_client = OpenAI(
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_ENDPOINT
)

logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


# ==========================================
# 3. Generate question embedding
# ==========================================

def generate_embedding(text: str):

    response = openai_client.embeddings.create(
        model=EMBEDDING_DEPLOYMENT,
        input=text
    )

    return response.data[0].embedding


# ==========================================
# 4. Retrieve documents from Azure Search
# ==========================================

def search_documents(question: str):

    start_time = time.perf_counter()

    # Generate embedding
    embedding_start = time.perf_counter()

    query_vector = generate_embedding(question)

    embedding_latency_ms = round(
        (time.perf_counter() - embedding_start) * 1000, 2
    )

    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=TOP_K,
        fields=VECTOR_FIELD
    )

    # Hybrid search + semantic ranking
    search_start = time.perf_counter()

    results = search_client.search(
        search_text=question,
        vector_queries=[vector_query],
        query_type="semantic",
        semantic_configuration_name=SEMANTIC_CONFIG,
        top=TOP_K,
        filter=f"file_name eq '{FILE_NAME}'",
        select=[
            "id",
            "file_name",
            "page_number",
            "chunk_number",
            CONTENT_FIELD
        ]
    )

    retrieved_chunks = []

    for rank, result in enumerate(results, start=1):

        chunk = {
            "rank": rank,
            "id": result.get("id"),
            "file_name": result.get("file_name"),
            "page_number": result.get("page_number"),
            "chunk_number": result.get("chunk_number"),
            "content": result.get(CONTENT_FIELD),
            "search_score": result.get("@search.score"),
            "semantic_score": result.get(
                "@search.reranker_score"
            )
        }

        retrieved_chunks.append(chunk)

    search_latency_ms = round(
        (time.perf_counter() - search_start) * 1000, 2
    )

    retrieval_latency_ms = round(
        (time.perf_counter() - start_time) * 1000, 2
    )

    # ======================================
    # 5. Retrieval metrics
    # ======================================

    search_scores = [
        c["search_score"]
        for c in retrieved_chunks
        if c["search_score"] is not None
    ]

    semantic_scores = [
        c["semantic_score"]
        for c in retrieved_chunks
        if c["semantic_score"] is not None
    ]

    metrics = {
        "embedding_latency_ms": embedding_latency_ms,
        "search_latency_ms": search_latency_ms,
        "retrieval_latency_ms": retrieval_latency_ms,
        "retrieved_count": len(retrieved_chunks),
        "average_search_score": (
            round(sum(search_scores) / len(search_scores), 4)
            if search_scores else None
        ),
        "average_semantic_score": (
            round(sum(semantic_scores) / len(semantic_scores), 4)
            if semantic_scores else None
        ),
        "empty_results": len(retrieved_chunks) == 0
    }

    logger.info(json.dumps({
        "event": "RETRIEVAL",
        **metrics,
        "status": "SUCCESS"
    }))

    print("\n========== RETRIEVAL METRICS ==========")

    for metric, value in metrics.items():
        print(f"{metric}: {value}")

    for chunk in retrieved_chunks:

        print(f"\n========== CHUNK {chunk['rank']} ==========")

        print("File:", chunk["file_name"])
        print("Page:", chunk["page_number"])
        print("Chunk:", chunk["chunk_number"])
        print("Search score:", chunk["search_score"])
        print("Semantic score:", chunk["semantic_score"])

        print("\nContent:")
        print(chunk["content"])

    return {
        "chunks": retrieved_chunks,
        "metrics": metrics
    }


# ==========================================
# 6. Generate answer using Azure OpenAI
# ==========================================

def generate_answer(question: str, chunks: list):

    # Do not call LLM if retrieval returned nothing
    if not chunks:
        return {
            "answer": "I could not find relevant information in the available documents.",
            "sources": [],
            "metrics": {
                "response_latency_ms": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0
            }
        }

    # Prepare context from retrieved chunks
    context_parts = []

    sources = []

    for chunk in chunks:

        source = (
            f"[Source {chunk['rank']}: "
            f"{chunk['file_name']}, "
            f"Page {chunk['page_number']}, "
            f"Chunk {chunk['chunk_number']}]"
        )

        context_parts.append(
            f"{source}\n{chunk['content']}"
        )

        sources.append({
            "file_name": chunk["file_name"],
            "page_number": chunk["page_number"],
            "chunk_number": chunk["chunk_number"]
        })

    context = "\n\n".join(context_parts)

    # System prompt
    system_prompt = """
    You are a helpful question-answering assistant.

    Answer the user's question using ONLY the provided context.

    Rules:
    1. Do not use outside knowledge.
    2. Do not invent facts or assumptions.
    3. If the context does not contain the answer,
       clearly say that the information is not available
       in the provided documents.
    4. Provide a clear and concise answer.
    5. Mention the relevant source and page number
       when answering.
    """

    user_prompt = f"""
    Context:
    {context}

    Question:
    {question}

    Answer:
    """

    # Call Azure OpenAI
    start_time = time.perf_counter()

    response = openai_client.chat.completions.create(
        model=CHAT_DEPLOYMENT,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        temperature=0
    )

    response_latency_ms = round(
        (time.perf_counter() - start_time) * 1000, 2
    )

    answer = response.choices[0].message.content or ""

    # Token usage
    usage = response.usage

    input_tokens = usage.prompt_tokens if usage else 0
    output_tokens = usage.completion_tokens if usage else 0
    total_tokens = usage.total_tokens if usage else 0

    # ======================================
    # 7. Response observability
    # ======================================

    response_metrics = {
        "response_latency_ms": response_latency_ms,
        "answer_length": len(answer),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens
    }

    logger.info(json.dumps({
        "event": "MODEL_RESPONSE",
        **response_metrics,
        "status": "SUCCESS"
    }))

    return {
        "answer": answer,
        "sources": sources,
        "metrics": response_metrics
    }


# ==========================================
# 8. Complete RAG pipeline
# ==========================================

def ask_question(question: str):

    rag_start = time.perf_counter()

    # Step 1: Retrieve relevant chunks
    retrieval_result = search_documents(question)

    chunks = retrieval_result["chunks"]

    # Step 2: Generate answer using retrieved context
    answer_result = generate_answer(question, chunks)

    total_rag_latency_ms = round(
        (time.perf_counter() - rag_start) * 1000, 2
    )

    # Step 3: Final RAG metrics
    rag_metrics = {
        "retrieval_latency_ms":
            retrieval_result["metrics"]["retrieval_latency_ms"],

        "response_latency_ms":
            answer_result["metrics"]["response_latency_ms"],

        "total_rag_latency_ms": total_rag_latency_ms,

        "retrieved_count": len(chunks),

        "input_tokens":
            answer_result["metrics"]["input_tokens"],

        "output_tokens":
            answer_result["metrics"]["output_tokens"],

        "total_tokens":
            answer_result["metrics"]["total_tokens"]
    }

    logger.info(json.dumps({
        "event": "RAG_REQUEST",
        **rag_metrics,
        "status": "SUCCESS"
    }))

    # ======================================
    # 9. Display final answer
    # ======================================

    print("\n========== GENERATED ANSWER ==========")

    print(answer_result["answer"])

    print("\n========== SOURCES ==========")

    for source in answer_result["sources"]:
        print(
            f"{source['file_name']} | "
            f"Page {source['page_number']} | "
            f"Chunk {source['chunk_number']}"
        )

    print("\n========== RAG METRICS ==========")

    for metric, value in rag_metrics.items():
        print(f"{metric}: {value}")

    return {
        "question": question,
        "answer": answer_result["answer"],
        "contexts": [
            chunk["content"] for chunk in chunks
        ],
        "sources": answer_result["sources"],
        "retrieval_metrics": retrieval_result["metrics"],
        "response_metrics": answer_result["metrics"],
        "rag_metrics": rag_metrics
    }


# ==========================================
# 10. Interactive testing
# ==========================================

def main():

    print("====================================")
    print(" Azure AI Search Complete RAG")
    print("====================================")

    print("Index:", INDEX_NAME)
    print("Embedding:", EMBEDDING_DEPLOYMENT)
    print("Chat model:", CHAT_DEPLOYMENT)
    print("Top K:", TOP_K)

    print("\nConnected. Ask your questions.")

    while True:

        question = input("\nQuestion: ").strip()

        if question.lower() in {"exit", "quit"}:
            print("Exiting...")
            break

        if not question:
            continue

        try:
            ask_question(question)

        except Exception as exc:

            logger.exception("RAG pipeline failed")

            print(
                "\nRAG pipeline failed:",
                type(exc).__name__,
                str(exc)
            )


if __name__ == "__main__":
    main()
