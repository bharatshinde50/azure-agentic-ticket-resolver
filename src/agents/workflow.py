import os
from typing import Literal, TypedDict
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from langchain_openai import AzureChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from src.guardrails.pii_scrubber import PIIScrubber
from src.tools.hybrid_search import RunbookRetriever

CONFIDENCE_THRESHOLD = 0.85
HIGH_RISK_CATEGORIES = {"Security_Incident", "Production_DB_Access"}


class TicketState(TypedDict):
    ticket_id: str
    raw_text: str
    sanitized_text: str
    pii_detected: list[str]
    category: str
    severity: str
    retrieved_docs: list[dict]
    draft_resolution: str
    confidence_score: float
    route: Literal["auto_resolve", "hitl_escalation"]


class TriageOutput(BaseModel):
    category: str = Field(description="e.g., Network_VPN, Software_Access, Security_Incident")
    severity: str = Field(description="Low, Medium, High, Critical")
    search_query: str = Field(description="Optimized query for IT runbook retrieval")


class ResolutionOutput(BaseModel):
    resolution_steps: str = Field(description="Clear, step-by-step resolution grounded in runbooks")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Groundedness confidence (0.0-1.0)")


token_provider = get_bearer_token_provider(
    DefaultAzureCredential(), "https://azure.com"
)

# Tiered FinOps Model Strategy
triage_llm = AzureChatOpenAI(
    azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
    azure_deployment="gpt-4o-mini",
    api_version="2024-10-21",
    azure_ad_token_provider=token_provider,
    temperature=0,
).with_structured_output(TriageOutput)

resolver_llm = AzureChatOpenAI(
    azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
    azure_deployment="gpt-4o",
    api_version="2024-10-21",
    azure_ad_token_provider=token_provider,
    temperature=0,
).with_structured_output(ResolutionOutput)

scrubber = PIIScrubber()
retriever = RunbookRetriever()


def redact_pii_node(state: TicketState) -> dict:
    sanitized, entities = scrubber.redact(state["raw_text"])
    return {"sanitized_text": sanitized, "pii_detected": entities}


def triage_node(state: TicketState) -> dict:
    prompt = f"Classify this IT support ticket and generate a search query:\n\n{state['sanitized_text']}"
    result: TriageOutput = triage_llm.invoke(prompt)
    docs = retriever.search_runbooks(result.search_query)
    return {
        "category": result.category,
        "severity": result.severity,
        "retrieved_docs": docs,
    }


def resolve_node(state: TicketState) -> dict:
    context = "\n\n".join(
        [f"[{d['title']}] (ID: {d['id']}): {d['content']}" for d in state["retrieved_docs"]]
    )
    prompt = (
        "Draft a resolution strictly grounded in the provided IT runbooks. "
        "If runbooks do not cover the issue, set confidence_score below 0.5.\n\n"
        f"Ticket:\n{state['sanitized_text']}\n\nRunbooks:\n{context}"
    )
    result: ResolutionOutput = resolver_llm.invoke(prompt)
    return {
        "draft_resolution": result.resolution_steps,
        "confidence_score": result.confidence_score,
    }


def governance_gate(state: TicketState) -> Literal["auto_resolve", "hitl_escalation"]:
    if state["category"] in HIGH_RISK_CATEGORIES:
        return "hitl_escalation"
    if state["confidence_score"] < CONFIDENCE_THRESHOLD or not state["retrieved_docs"]:
        return "hitl_escalation"
    return "auto_resolve"


def auto_resolve_node(state: TicketState) -> dict:
    # Integration hook for ServiceNow / Jira auto-close API
    return {"route": "auto_resolve"}


def hitl_escalation_node(state: TicketState) -> dict:
    # Integration hook for Engineer Review Queue with draft + citations
    return {"route": "hitl_escalation"}


def build_graph():
    builder = StateGraph(TicketState)
    builder.add_node("redact_pii", redact_pii_node)
    builder.add_node("triage", triage_node)
    builder.add_node("resolve", resolve_node)
    builder.add_node("auto_resolve", auto_resolve_node)
    builder.add_node("hitl_escalation", hitl_escalation_node)

    builder.add_edge(START, "redact_pii")
    builder.add_edge("redact_pii", "triage")
    builder.add_edge("triage", "resolve")
    builder.add_conditional_edges("resolve", governance_gate)
    builder.add_edge("auto_resolve", END)
    builder.add_edge("hitl_escalation", END)

    return builder.compile()
