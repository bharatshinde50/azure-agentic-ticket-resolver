import os
from azure.ai.textanalytics import TextAnalyticsClient
from azure.identity import DefaultAzureCredential


class PIIScrubber:
    def __init__(self) -> None:
        endpoint = os.environ["AZURE_LANGUAGE_ENDPOINT"]
        credential = DefaultAzureCredential()
        self.client = TextAnalyticsClient(endpoint=endpoint, credential=credential)

    def redact(self, text: str) -> tuple[str, list[str]]:
        """Redacts PII from raw ticket text and returns (redacted_text, entity_categories)."""
        response = self.client.recognize_pii_entities([text], language="en")
        doc = response[0]
        if doc.is_error:
            raise RuntimeError(f"PII redaction failed: {doc.error.message}")

        categories = list({entity.category for entity in doc.entities})
        return doc.redacted_text, categories
