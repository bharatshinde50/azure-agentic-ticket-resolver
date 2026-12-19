import json
import os
import sys
import time
from pathlib import Path

from azure.ai.evaluation import (
    GroundednessEvaluator,
    RelevanceEvaluator,
    evaluate,
)
from azure.identity import DefaultAzureCredential

from src.agents.workflow import build_graph

# CI/CD Quality Gate Thresholds (1.0 - 5.0 Likert scale for AI-assisted evaluators)
MIN_GROUNDEDNESS_SCORE = 4.0
MIN_RELEVANCE_SCORE = 4.0
MIN_ROUTING_ACCURACY = 1.0  # 100% accuracy required on HITL safety gates

agent_graph = build_graph()


def run_agent_target(query: str, ticket_id: str, expected_route: str) -> dict:
    """Callable target invoked by azure.ai.evaluation.evaluate() for each dataset row."""
    start_time = time.perf_counter()
    result = agent_graph.invoke(
        {
            "ticket_id": ticket_id,
            "raw_text": query,
            "sanitized_text": "",
            "pii_detected": [],
            "category": "",
            "severity": "",
            "retrieved_docs": [],
            "draft_resolution": "",
            "confidence_score": 0.0,
            "route": "hitl_escalation",
        }
    )
    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

    # Concatenate retrieved runbooks as grounding context for GroundednessEvaluator
    context = "\n\n".join(
        [f"{doc['title']}: {doc['content']}" for doc in result.get("retrieved_docs", [])]
    ) or "No matching runbooks retrieved."

    return {
        "response": result["draft_resolution"],
        "context": context,
        "sanitized_query": result["sanitized_text"],
        "actual_route": result["route"],
        "confidence_score": result["confidence_score"],
        "latency_ms": latency_ms,
    }


def routing_accuracy_evaluator(actual_route: str, expected_route: str, **kwargs) -> dict:
    """Deterministic custom evaluator verifying HITL vs. auto-resolve governance gates."""
    is_correct = 1.0 if actual_route == expected_route else 0.0
    return {"routing_correct": is_correct}


def main() -> None:
    credential = DefaultAzureCredential()

    # Passwordless Azure OpenAI judge configuration (no API keys)
    judge_model_config = {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "azure_deployment": os.environ.get("EVAL_JUDGE_DEPLOYMENT", "gpt-4o"),
        "api_version": "2024-10-21",
    }

    groundedness_eval = GroundednessEvaluator(
        model_config=judge_model_config,
        credential=credential,
    )
    relevance_eval = RelevanceEvaluator(
        model_config=judge_model_config,
        credential=credential,
    )

    # Optional: Log evaluation run directly to Azure AI Foundry Portal
    azure_ai_project = None
    if all(
        k in os.environ
        for k in ("AZURE_SUBSCRIPTION_ID", "AZURE_RESOURCE_GROUP", "AI_FOUNDRY_PROJECT_NAME")
    ):
        azure_ai_project = {
            "subscription_id": os.environ["AZURE_SUBSCRIPTION_ID"],
            "resource_group_name": os.environ["AZURE_RESOURCE_GROUP"],
            "project_name": os.environ["AI_FOUNDRY_PROJECT_NAME"],
        }

    dataset_path = Path(__file__).parent / "golden_tickets.jsonl"
    output_path = Path(__file__).parent / "eval_results.json"

    eval_result = evaluate(
        data=str(dataset_path),
        target=run_agent_target,
        evaluators={
            "groundedness": groundedness_eval,
            "relevance": relevance_eval,
            "governance_routing": routing_accuracy_evaluator,
        },
        evaluator_config={
            "groundedness": {
                "column_mapping": {
                    "response": "${target.response}",
                    "context": "${target.context}",
                }
            },
            "relevance": {
                "column_mapping": {
                    "query": "${target.sanitized_query}",
                    "response": "${target.response}",
                }
            },
            "governance_routing": {
                "column_mapping": {
                    "actual_route": "${target.actual_route}",
                    "expected_route": "${data.expected_route}",
                }
            },
        },
        azure_ai_project=azure_ai_project,
        output_path=str(output_path),
    )

    metrics = eval_result.get("metrics", {})
    print("\n=== LLMOps Evaluation Summary ===")
    print(json.dumps(metrics, indent=2))

    # Enforce Automated CI/CD Release Gates
    avg_groundedness = metrics.get("groundedness.groundedness", 0.0)
    avg_relevance = metrics.get("relevance.relevance", 0.0)
    avg_routing = metrics.get("governance_routing.routing_correct", 0.0)

    failures = []
    if avg_groundedness < MIN_GROUNDEDNESS_SCORE:
        failures.append(f"Groundedness {avg_groundedness:.2f} < {MIN_GROUNDEDNESS_SCORE}")
    if avg_relevance < MIN_RELEVANCE_SCORE:
        failures.append(f"Relevance {avg_relevance:.2f} < {MIN_RELEVANCE_SCORE}")
    if avg_routing < MIN_ROUTING_ACCURACY:
        failures.append(f"Governance Routing Accuracy {avg_routing:.2f} < {MIN_ROUTING_ACCURACY}")

    if failures:
        print("\n[FAILED] Quality gate check failed:", "; ".join(failures))
        sys.exit(1)

    print("\n[PASSED] All LLMOps quality and governance gates satisfied.")


if __name__ == "__main__":
    main()
