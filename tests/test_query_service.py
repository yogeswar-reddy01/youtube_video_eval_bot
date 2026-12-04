import unittest
from types import SimpleNamespace
from unittest.mock import patch

from langchain_core.documents import Document
from service.RAG_service import RAGService
from service.query_service import QueryService


class FakeLLM:
    def __init__(self, content):
        self.content = content

    def invoke(self, prompt):
        return SimpleNamespace(content=self.content)


class QueryServiceTests(unittest.TestCase):
    def test_rewrite_accepts_text_content_blocks(self):
        service = QueryService(
            FakeLLM([{"type": "text", "text": "refined query"}])
        )

        self.assertEqual(service.rewrite_query("original query"), "refined query")

    def test_expand_parses_json_array_in_text_content_blocks(self):
        service = QueryService(
            FakeLLM([{"type": "text", "text": '["variant one", "variant two"]'}])
        )

        self.assertEqual(
            service.expand_query("base query"),
            ["base query", "variant one", "variant two"],
        )

    def test_rag_output_is_returned_as_segments(self):
        service = object.__new__(RAGService)

        self.assertEqual(
            service.parse_output('{"segments":[{"sentence":"answer","timestamp":"00:12"}]}'),
            {"segments": [{"sentence": "answer", "timestamp": "00:12"}]},
        )

    def test_rag_returns_empty_segments_when_retrieval_finds_nothing(self):
        service = object.__new__(RAGService)
        service.enhanced_retrieval = lambda query, video_id: []

        self.assertEqual(service.ask("question", "video-id"), {"segments": []})

    @patch("service.RAG_service.RerankerService.rerank")
    def test_rag_replaces_untrusted_llm_timestamps(self, rerank):
        doc = Document(
            page_content="Relevant transcript text",
            metadata={"start_time": 83.7},
        )
        rerank.return_value = [doc]
        result = {"segments": [{"sentence": "Relevant answer", "timestamp": "00:02"}]}

        grounded = RAGService.ground_timestamps(result, [doc])

        self.assertEqual(grounded["segments"][0]["timestamp"], "01:23")


if __name__ == "__main__":
    unittest.main()
