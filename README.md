# AI-Projects

# Enterprise Agentic IT Support Ticket Triage & Resolution Application

[![Azure AI Foundry](https://shields.io)](https://microsoft.com)
[![Python 3.11+](https://shields.io)](https://python.org)
[![LangGraph](https://shields.io)](https://github.io)
[![Infrastructure](https://shields.io)](https://microsoft.com)

An event-driven, production-grade agentic AI architecture built on **Azure AI Foundry** and **LangGraph**. This automates enterprise IT support ticket classification, knowledge retrieval, and resolution drafting while enforcing pre-inference PII redaction, passwordless Zero-Trust security, and confidence-based Human-in-the-Loop (HITL) governance.

---

## 1. Business Problem & Solution Overview
Enterprise IT service desks face high ticket volumes, slow Mean Time to Resolution (MTTR), and strict data privacy requirements. LLM wrappers typically has following issues -  factual inaccuracies, exposed sensitive data, and lack of deterministic fallback paths.

**Architectural Outcomes:**
* **Automated L1/L2 Resolution:** Resolves repetitive access, software, and configuration tickets using grounded enterprise runbooks.
* **Zero-Trust Privacy:** Scrubs Personally Identifiable Information (PII) via Azure AI Language *before* prompts reach foundation models.
* **Deterministic Governance:** Routes low-confidence or high-risk actions (e.g., production database access) to human engineers with full diagnostic context.

---

## 2. System Architecture

```mermaid
flowchart TD
    subgraph Ingestion ["1. Event-Driven Ingestion"]
        ITSM["ITSM Webhook<br/>(ServiceNow / Jira)"] -->|POST /tickets| APIM["FastAPI Gateway<br/>(Azure Container Apps)"]
        APIM -->|Enqueue Payload| SB["Azure Service Bus<br/>(Dead-Letter Enabled)"]
    end

    subgraph Guardrails ["2. Pre-Inference Security"]
        SB -->|Async Worker| PII["Azure AI Language<br/>(PII Redaction)"]
        PII -->|Sanitized Text| ORCH["LangGraph State Machine<br/>(State persisted in Cosmos DB)"]
    end

    subgraph AgenticWorkflow ["3. Multi-Agent Orchestration (Azure AI Foundry)"]
        ORCH --> TRIAGE["Triage Agent<br/>(GPT-4o-mini)"]
        TRIAGE -->|Category & Severity| SEARCH["Azure AI Search<br/>(Hybrid: Vector + BM25 + Semantic)"]
        SEARCH -->|Grounded Runbooks| RESOLVER["Resolution Agent<br/>(GPT-4o)"]
        RESOLVER --> EVAL{"Confidence &<br/>Groundedness >= 0.85?"}
    end

    subgraph ActionAndHITL ["4. Execution & Governance"]
        EVAL -->|Yes: Auto-Resolve| ITSM_UPD["Update Ticket & Notify User"]
        EVAL -->|No: Escalate| HITL["Human-in-the-Loop Queue<br/>(Draft + Citations Attached)"]
    end

    subgraph Observability ["5. LLMOps & Security Backbone"]
        MI["Azure Managed Identity<br/>(Passwordless RBAC)"] -.-> AgenticWorkflow
        MON["Azure Monitor & App Insights<br/>(Token Cost, Latency, Eval Scores)"] -.-> AgenticWorkflow
    end
```

---

## 3. Key Architectural Decisions & Trade-offs

Detailed records are available in [`/docs/architecture/adr/`](./docs/architecture/adr/):

| Decision Area | Selected Pattern / Service | Architectural Rationale |
| :--- | :--- | :--- |
| **Ingestion & Resilience** | **Azure Service Bus** over Event Grid | Provides FIFO sessions, built-in Dead-Letter Queues (DLQ), and peak-load leveling during IT outages without dropping tickets. |
| **Agent Orchestration** | **LangGraph + Cosmos DB** | Enables cyclic self-correction loops, deterministic routing gates, and durable checkpointing across multi-step workflows. |
| **Knowledge Grounding** | **Azure AI Search (Hybrid)** | Combines dense vector embeddings with BM25 keyword matching and L2 semantic reranking to accurately match exact error codes (e.g., `ERR_CONNECTION_REFUSED`). |
| **Model Routing (FinOps)** | **Tiered Model Strategy** | Uses `gpt-4o-mini` for lightweight classification/triage and reserves `gpt-4o` for complex multi-step reasoning, cutting token spend by ~60%. |
| **Security & Identity** | **Managed Identity + AI Language** | Eliminates static API keys via Entra ID RBAC and enforces deterministic PII masking prior to model inference. |

---

## 4. FinOps & Scalability Estimate
Estimated monthly Azure consumption for **10,000 support tickets/month** (avg. 1,500 input tokens + 500 output tokens per ticket):

* **Azure AI Foundry (`gpt-4o-mini` triage + `gpt-4o` resolution):** ~\$45 – \$65 / mo
* **Azure AI Search (Basic Tier - 15GB storage, Semantic Ranker):** ~\$75 / mo
* **Azure Service Bus (Standard Tier):** ~\$10 / mo
* **Azure Cosmos DB (Serverless / Low-RU State Store):** ~\$15 / mo
* **Azure Container Apps (Scale-to-zero workers):** ~\$20 / mo
* **Estimated Total:** **~\$165 – \$185 / month** (~\$0.018 per ticket processed)

---

## 5. Repository Structure

```text
├── .github/workflows/       # CI/CD: Ruff linting, Pytest, Bicep what-if validation
├── docs/
│   └── architecture/
│       └── adr/             # Architecture Decision Records (ADRs)
├── infra/                   # Modular Azure Bicep IaC templates
├── src/
│   ├── agents/              # LangGraph nodes, state schema, and Foundry clients
│   ├── api/                 # FastAPI webhook receiver & health endpoints
│   ├── guardrails/          # Azure AI Language PII scrubber & Content Safety
│   └── tools/               # Azure AI Search hybrid retriever & ITSM connectors
├── tests/
│   └── evals/               # Azure AI Evaluation SDK groundedness & latency suites
└── pyproject.toml
```

---

## 6. Getting Started

### Prerequisites
* Azure Subscription with **Azure AI Foundry** access
* Azure CLI (`az`), Python 3.11+, and Docker

### Local Development
1. **Clone and install dependencies:**
   ```bash
   git clone https://github.com/bharatshinde50/azure-agentic-ticket-resolver.git
   cd azure-agentic-ticket-resolver
   pip install -e ".[dev]"
   ```
2. **Authenticate via Azure CLI (Passwordless Local Auth):**
   ```bash
   az login
   cp .env.example .env
   ```
3. **Deploy Azure Infrastructure (Bicep):**
   ```bash
   az deployment group create \
     --resource-group rg-agentic-support-dev \
     --template-file infra/main.bicep \
     --parameters environment=dev
   ```
4. **Run the FastAPI Service & Worker:**
   ```bash
   uvicorn src.api.main:app --reload
   ```
