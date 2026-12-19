import os
from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import QueryType, VectorizableTextQuery


class RunbookRetriever:
    def __init__(self) -> None:
        endpoint = os.environ["AZURE_SEARCH_ENDPOINT"]
        index_name = os.environ["AZURE_SEARCH_INDEX"]
        credential = DefaultAzureCredential()
        self.client = SearchClient(
            endpoint=endpoint, index_name=index_name, credential=credential
        )

    def search_runbooks(self, query: str, top_k: int = 3) -> list[dict]:
        """Executes hybrid vector + keyword search with L2 semantic reranking."""
        vector_query = VectorizableTextQuery(
            text=query, k_nearest_neighbors=top_k, fields="content_vector"
        )
        results = self.client.search(
            search_text=query,
            vector_queries=[vector_query],
            query_type=QueryType.SEMANTIC,
            semantic_configuration_name="runbook-semantic-config",
            top=top_k,
            select=["id", "title", "content", "category"],
        )

        return [
            {
                "id": doc["id"],
                "title": doc["title"],
                "content": doc["content"],
                "score": doc.get("@search.reranker_score", 0.0),
            }
            for doc in results
        ]
