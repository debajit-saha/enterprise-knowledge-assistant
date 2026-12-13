import asyncio
import csv
import json
import os
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

from ragas.embeddings import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerCorrectness,
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

DATASET_PATH = BASE_DIR / "evaluation" / "dataset.json"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"
API_URL = os.getenv("RAG_API_URL", "http://127.0.0.1:8000/api/v1/chat")

AZURE_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
CHAT_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT")
EMBEDDING_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")


async def evaluate_response(
    question: str,
    answer: str,
    contexts: list[str],
    reference: str,
    metrics: dict,
) -> dict[str, float]:
    faithfulness = await metrics["faithfulness"].ascore(
        user_input=question,
        retrieved_contexts=contexts,
        response=answer,
    )
    answer_relevancy = await metrics["answer_relevancy"].ascore(
        user_input=question,
        response=answer,
    )
    context_precision = await metrics["context_precision"].ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference,
    )
    context_recall = await metrics["context_recall"].ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference,
    )
    answer_correctness = await metrics["answer_correctness"].ascore(
        user_input=question,
        response=answer,
        reference=reference,
    )

    return {
        "faithfulness": round(faithfulness.value, 3),
        "answer_relevancy": round(answer_relevancy.value, 3),
        "context_precision": round(context_precision.value, 3),
        "context_recall": round(context_recall.value, 3),
        "answer_correctness": round(answer_correctness.value, 3),
    }


async def main() -> None:
    required = {
        "AZURE_OPENAI_ENDPOINT": AZURE_ENDPOINT,
        "AZURE_OPENAI_API_KEY": AZURE_API_KEY,
        "AZURE_OPENAI_DEPLOYMENT": CHAT_DEPLOYMENT,
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT": EMBEDDING_DEPLOYMENT,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing evaluator configuration: " + ", ".join(missing)
        )

    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    llm_client = AsyncOpenAI(api_key=AZURE_API_KEY, base_url=AZURE_ENDPOINT)
    embedding_client = AsyncOpenAI(
        api_key=AZURE_API_KEY,
        base_url=AZURE_ENDPOINT,
    )

    try:
        evaluator_llm = llm_factory(CHAT_DEPLOYMENT, client=llm_client)
        evaluator_embeddings = embedding_factory(
            provider="openai",
            model=EMBEDDING_DEPLOYMENT,
            client=embedding_client,
            interface="modern",
        )
        metrics = {
            "faithfulness": Faithfulness(llm=evaluator_llm),
            "answer_relevancy": AnswerRelevancy(
                llm=evaluator_llm,
                embeddings=evaluator_embeddings,
            ),
            "context_precision": ContextPrecision(llm=evaluator_llm),
            "context_recall": ContextRecall(llm=evaluator_llm),
            "answer_correctness": AnswerCorrectness(
                llm=evaluator_llm,
                embeddings=evaluator_embeddings,
            ),
        }

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        results = []
        failures = []

        print(f"Starting RAG evaluation: {len(dataset)} questions")
        print(f"API endpoint: {API_URL}")

        async with httpx.AsyncClient(timeout=180.0) as api_client:
            for index, test_case in enumerate(dataset, start=1):
                question = test_case["question"]
                reference = test_case["reference"]
                print(f"\n[{index}/{len(dataset)}] {question}")

                try:
                    response = await api_client.post(
                        API_URL,
                        json={"question": question},
                    )
                    response.raise_for_status()
                    rag_result = response.json()

                    answer = rag_result["answer"]
                    contexts = rag_result.get("contexts", [])

                    # Retrieval metrics are not meaningful without retrieved context.
                    scores = {}
                    if contexts:
                        scores = await evaluate_response(
                            question=question,
                            answer=answer,
                            contexts=contexts,
                            reference=reference,
                            metrics=metrics,
                        )

                    results.append({
                        "question": question,
                        "reference": reference,
                        "answer": answer,
                        "contexts": contexts,
                        "scores": scores,
                        "rag_metrics": rag_result.get("rag_metrics", {}),
                    })
                    print("Ragas scores:", scores or "Skipped: no contexts")

                except Exception as exc:
                    failures.append({
                        "question": question,
                        "error": f"{type(exc).__name__}: {exc}",
                    })
                    print(f"Failed test case {index}: {type(exc).__name__}: {exc}")

        metric_names = [
            "faithfulness",
            "answer_relevancy",
            "context_precision",
            "context_recall",
            "answer_correctness",
        ]
        average_scores = {}
        for metric in metric_names:
            values = [
                item["scores"][metric]
                for item in results
                if metric in item["scores"]
            ]
            if values:
                average_scores[metric] = round(sum(values) / len(values), 3)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = RESULTS_DIR / f"evaluation_{timestamp}.json"
        csv_path = RESULTS_DIR / f"evaluation_{timestamp}.csv"

        report = {
            "total_test_cases": len(dataset),
            "successful_requests": len(results),
            "failed_requests": len(failures),
            "average_scores": average_scores,
            "failures": failures,
            "results": results,
        }
        json_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        with csv_path.open("w", newline="", encoding="utf-8") as file:
            fieldnames = ["question", *metric_names]
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for item in results:
                writer.writerow({
                    "question": item["question"],
                    **item["scores"],
                })

        print("\n========== EVALUATION SUMMARY ==========")
        print("Successful requests:", len(results))
        print("Failed requests:", len(failures))
        print("Average scores:", average_scores)
        print("JSON saved:", json_path)
        print("CSV saved:", csv_path)

    finally:
        await llm_client.close()
        await embedding_client.close()


if __name__ == "__main__":
    asyncio.run(main())
