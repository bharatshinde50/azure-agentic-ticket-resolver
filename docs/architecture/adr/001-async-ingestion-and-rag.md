# ADR-001: Asynchronous Ticket Ingestion & Hybrid RAG Knowledge Grounding

* **Status:** Accepted
* **Date:** 2026-12-19
* **Deciders:** AI Solutions Architecture

## Context
Enterprise IT support ticket volume is bursty—major incidents (e.g., VPN outages or identity provider failures) can trigger hundreds of simultaneous tickets within minutes. Additionally, IT runbooks and historical tickets contain exact error codes, CLI commands, and server names alongside natural language descriptions.

A synchronous HTTP-to-LLM architecture risks API rate-limit failures (`HTTP 429`), dropped webhooks, and poor retrieval accuracy when relying solely on dense vector similarity.

## Decision
1. **Asynchronous Queue-Based Load Leveling:** Decouple ticket ingestion from agent execution using **Azure Service Bus (Standard Tier)** between the FastAPI webhook gateway and the LangGraph worker pool. Enable Dead-Letter Queues (DLQ) for poison-message isolation.
2. **Hybrid Search with Semantic Reranking:** Use **Azure AI Search** combining dense vector search (embeddings), sparse keyword search (BM25), and the L2 Semantic Ranker to retrieve historical resolutions and SOPs.
3. **Durable Agent Checkpointing:** Persist LangGraph state transitions in **Azure Cosmos DB** to support retries without re-running completed steps.

## Alternatives Considered
* **Azure Event Grid:** Rejected for primary worker ingestion because Service Bus provides native FIFO message sessions, peek-lock semantics, and strict queue-depth backpressure control.
* **Pure Vector Search (pgvector / Qdrant):** Rejected because dense embeddings often dilute exact alphanumeric error codes (e.g., `0x80070005` or `ERR_SSL_PROTOCOL_ERROR`), whereas BM25 + Semantic Reranking preserves exact token matches.

## Consequences
* **Positive:** Zero dropped tickets during traffic spikes; automatic retry with exponential backoff; high precision on technical error codes.
* **Negative:** Slight increase in end-to-end latency (~1–2 seconds queue overhead) and additional infrastructure cost (~$10/mo for Service Bus Standard).
