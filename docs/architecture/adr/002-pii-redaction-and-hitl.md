# ADR-002: Pre-Inference PII Redaction & Confidence-Based Human-in-the-Loop (HITL)

* **Status:** Accepted
* **Date:** 2026-12-19
* **Deciders:** AI Solutions Architecture

## Context
Employees frequently paste sensitive information into IT support tickets—including passwords, IP addresses, employee IDs, phone numbers, and payroll details. Furthermore, autonomous ticket closure carries operational risk if the agent hallucinates a troubleshooting step or misinterprets a critical security incident.

## Decision
1. **Pre-Inference Deterministic PII Scrubbing:** Route all raw ticket payloads through **Azure AI Language (PII Detection & Redaction)** *before* invoking any foundation model in Azure AI Foundry. Replace detected entities with typed placeholders (e.g., `[PERSON_1]`, `[IP_ADDRESS_1]`).
2. **Passwordless Zero-Trust Authentication:** Authenticate all microservice-to-Azure calls using **Microsoft Entra ID Managed Identities** with least-privilege RBAC roles, eliminating static API keys from environment variables and code.
3. **Confidence-Gated HITL Routing:** Implement a deterministic evaluation gate in **LangGraph**. Auto-resolve tickets only when:
   * Classification confidence is `>= 0.85`
   * Groundedness score against retrieved runbooks is `>= 0.85`
   * Ticket category is not flagged as high-risk (e.g., `Security_Incident`, `Production_DB_Access`).
   All other tickets route to an engineer review queue with the agent's draft response and source citations attached.

## Alternatives Considered
* **Prompt-Based PII Masking:** Rejected because relying on an LLM to ignore or redact PII still exposes raw sensitive data to the model inference endpoint and logs.
* **100% Autonomous Auto-Closure:** Rejected due to unacceptable blast radius on ambiguous or high-severity enterprise incidents.

## Consequences
* **Positive:** Strict compliance with enterprise data privacy standards; zero credential sprawl; safe human fallback path that accelerates engineer triage even when auto-resolution is bypassed.
* **Negative:** Adds ~150–250ms latency per ticket for the Azure AI Language API call.
