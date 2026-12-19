import json
import os
from azure.identity.aio import DefaultAzureCredential
from azure.servicebus import ServiceBusMessage
from azure.servicebus.aio import ServiceBusClient
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

app = FastAPI(title="Enterprise Agentic Ticket Resolver API", version="1.0.0")


class TicketWebhookPayload(BaseModel):
    ticket_id: str
    description: str
    requester_department: str


@app.get("/health")
async def health_check() -> dict:
    return {"status": "healthy"}


@app.post("/tickets", status_code=status.HTTP_202_ACCEPTED)
async def ingest_ticket(payload: TicketWebhookPayload) -> dict:
    """Validates incoming webhook and enqueues ticket to Azure Service Bus."""
    namespace = os.environ["AZURE_SERVICEBUS_FQDN"]
    queue_name = os.environ["AZURE_SERVICEBUS_QUEUE"]

    try:
        async with DefaultAzureCredential() as credential:
            async with ServiceBusClient(namespace, credential) as sb_client:
                sender = sb_client.get_queue_sender(queue_name=queue_name)
                async with sender:
                    message = ServiceBusMessage(
                        body=json.dumps(payload.model_dump()),
                        message_id=payload.ticket_id,
                    )
                    await sender.send_messages(message)
        return {"status": "queued", "ticket_id": payload.ticket_id}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to enqueue ticket for async processing.",
        ) from exc
