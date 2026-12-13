
import os
import asyncio
from dotenv import load_dotenv
from openai import AsyncOpenAI

from ragas.llms import llm_factory
from ragas.embeddings import embedding_factory
from ragas.metrics.collections import Faithfulness, AnswerRelevancy, ContextPrecision, ContextRecall, AnswerCorrectness
from evaluation_monitor import log_evaluation
import uuid
from azure_search_retriever import ask_question

load_dotenv()

# Azure Foundry client
client = AsyncOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    base_url=os.getenv("AZURE_OPENAI_ENDPOINT")
)

# Evaluator LLM
evaluator_llm = llm_factory(
    os.getenv("AZURE_OPENAI_DEPLOYMENT"),
    client=client
)

# Embedding model
evaluator_embeddings = embedding_factory(
    "openai",
    model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
    client=client
)

# Initialize metrics
faithfulness_metric = Faithfulness(
    llm=evaluator_llm
)

answer_relevancy_metric = AnswerRelevancy(
    llm=evaluator_llm,
    embeddings=evaluator_embeddings
)

context_precision_metric = ContextPrecision(
    llm=evaluator_llm
)

context_recall_metric = ContextRecall(
    llm=evaluator_llm
)

answer_correctness_metric = AnswerCorrectness(
    llm=evaluator_llm,
    embeddings=evaluator_embeddings
)


async def evaluate_response(question, context, answer):

    # 1. Faithfulness
    faithfulness_result = await faithfulness_metric.ascore(
        user_input=question,
        retrieved_contexts=context,
        response=answer
    )

    # 2. Answer Relevancy
    relevancy_result = await answer_relevancy_metric.ascore(
        user_input=question,
        response=answer
    )

    return {
        "faithfulness": round(faithfulness_result.value, 3),
        "answer_relevancy": round(relevancy_result.value, 3)
    }


async def evaluate_context_precision(question, contexts, reference):

    result = await context_precision_metric.ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference
    )

    return round(result.value, 3)


async def evaluate_context_recall(question, contexts, reference):

    result = await context_recall_metric.ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference
    )

    return round(result.value, 3)


async def evaluate_answer_correctness(question, answer, reference):

    result = await answer_correctness_metric.ascore(
        user_input=question,
        response=answer,
        reference=reference
    )

    return round(result.value, 3)


async def evaluate_all_metrics(question, contexts, answer, reference):

    # 1. Faithfulness
    faithfulness_result = await faithfulness_metric.ascore(
        user_input=question,
        retrieved_contexts=contexts,
        response=answer
    )

    # 2. Answer Relevancy
    relevancy_result = await answer_relevancy_metric.ascore(
        user_input=question,
        response=answer
    )

    # 3. Context Precision
    precision_result = await context_precision_metric.ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference
    )

    # 4. Context Recall
    recall_result = await context_recall_metric.ascore(
        user_input=question,
        retrieved_contexts=contexts,
        reference=reference
    )

    # 5. Answer Correctness
    correctness_result = await answer_correctness_metric.ascore(
        user_input=question,
        response=answer,
        reference=reference
    )

    # Combine all results
    evaluation_report = {
        "faithfulness": round(faithfulness_result.value, 3),
        "answer_relevancy": round(relevancy_result.value, 3),
        "context_precision": round(precision_result.value, 3),
        "context_recall": round(recall_result.value, 3),
        "answer_correctness": round(correctness_result.value, 3)
    }

    return evaluation_report


EVALUATION_DATASET = [
    {
        "question": "How many annual leave days do full-time employees receive?",
        "reference": (
            "Full-time employees receive 20 days of annual leave "
            "per calendar year."
        )
    },
    {
        "question": "How is annual leave calculated for new employees?",
        "reference": (
            "New employees receive a prorated annual leave allowance "
            "based on their start date."
        )
    },
    {
        "question": "How should employees submit leave requests?",
        "reference": (
            "Employees should submit leave requests through the "
            "company leave portal."
        )
    },
    {
        "question": (
            "What should employees do before making non-refundable "
            "travel arrangements?"
        ),
        "reference": (
            "Employees should obtain manager approval before making "
            "non-refundable travel arrangements."
        )
    },
    {
        "question": (
            "Who should employees contact if their leave balance "
            "is incorrect?"
        ),
        "reference": (
            "Employees should contact Human Resources with the "
            "relevant dates."
        )
    },
    {
        "question": (
            "What are the expectations for employees working remotely?"
        ),
        "reference": (
            "Employees should follow their team's agreed working hours "
            "and remain reachable through approved communication tools."
        )
    },
    {
        "question": (
            "How should employees protect confidential information "
            "while working remotely?"
        ),
        "reference": (
            "Employees should use approved devices, networks and "
            "applications, lock their screens when away, and report "
            "suspected security incidents promptly."
        )
    },
    {
        "question": (
            "What documents should employees retain for an insurance claim?"
        ),
        "reference": (
            "Employees should retain relevant invoices, prescriptions, "
            "discharge summaries and other documents requested by "
            "the insurer."
        )
    },
    {
        "question": "What is required before booking business travel?",
        "reference": (
            "Business travel should be approved before bookings are made. "
            "Employees must follow the travel and expense policy and "
            "retain itemized receipts."
        )
    }
]


async def main():

    all_evaluations = []
    all_runtime_metrics = []

    print("\n======================================")
    print("       BATCH RAG EVALUATION")
    print("======================================")

    print("Total test cases:", len(EVALUATION_DATASET))

    for index, test_case in enumerate(EVALUATION_DATASET, start=1):

        question = test_case["question"]
        reference = test_case["reference"]

        print(f"\n\n========== TEST CASE {index} ==========")
        print("Question:", question)

        try:
            # 1. Execute actual RAG pipeline
            rag_result = ask_question(question)

            # 2. Extract actual retrieved contexts and answer
            contexts = rag_result["contexts"]
            answer = rag_result["answer"]

            if not contexts:
                print("No contexts retrieved. Skipping evaluation.")
                continue

            # 3. Evaluate using all five Ragas metrics
            report = await evaluate_all_metrics(
                question=question,
                contexts=contexts,
                answer=answer,
                reference=reference
            )

            # 4. Store evaluation results
            all_evaluations.append(report)

            # 5. Store runtime metrics
            all_runtime_metrics.append(
                rag_result["rag_metrics"]
            )

            # 6. Log evaluation
            request_id = str(uuid.uuid4())

            log_evaluation(
                request_id=request_id,
                evaluation=report
            )

            print("\nGenerated answer:")
            print(answer)

            print("\nRagas evaluation:")
            print(report)

            print("\nRuntime metrics:")
            print(rag_result["rag_metrics"])

        except Exception as exc:
            print(
                f"Test case {index} failed: "
                f"{type(exc).__name__}: {exc}"
            )

    # ======================================
    # 7. Calculate average evaluation scores
    # ======================================

    if not all_evaluations:
        print("\nNo successful evaluations.")
        return

    metric_names = [
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
        "answer_correctness"
    ]

    average_scores = {}

    for metric in metric_names:

        values = [
            report[metric]
            for report in all_evaluations
        ]

        average_scores[metric] = round(
            sum(values) / len(values), 3
        )

    print("\n\n======================================")
    print("       AVERAGE RAGAS SCORES")
    print("======================================")

    for metric, score in average_scores.items():
        print(f"{metric}: {score}")

    # ======================================
    # 8. Calculate average runtime metrics
    # ======================================

    runtime_metric_names = [
        "retrieval_latency_ms",
        "response_latency_ms",
        "total_rag_latency_ms",
        "retrieved_count",
        "input_tokens",
        "output_tokens",
        "total_tokens"
    ]

    print("\n======================================")
    print("       AVERAGE RUNTIME METRICS")
    print("======================================")

    for metric in runtime_metric_names:

        values = [
            item[metric]
            for item in all_runtime_metrics
            if item.get(metric) is not None
        ]

        if values:
            average = round(sum(values) / len(values), 2)
            print(f"{metric}: {average}")

    print("\nSuccessful evaluations:", len(all_evaluations))
    print("Failed or skipped cases:",
          len(EVALUATION_DATASET) - len(all_evaluations))


if __name__ == "__main__":
    asyncio.run(main())
