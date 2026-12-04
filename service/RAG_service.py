import json

from langchain_core.prompts import PromptTemplate
from langsmith import traceable

from service.BM25_service import BM25Service
from service.LLM_service import LLMService
from service.reranker_service import RerankerService
from service.vector_service import VectorService
from service.query_service import QueryService
def format_docs(docs):
    formatted_docs = []
    for doc in docs:
        start = doc.metadata.get("start_time", 0)
        time = f"{int(start//60):02d}:{int(start%60):02d}"
        formatted_docs.append(f"[{time}] {doc.page_content}")
    return "\n\n".join(formatted_docs)

class RAGService:

    def __init__(self):
        self.vector_service = VectorService()
        self.llm = LLMService.get_llm()
        self.query_service = QueryService(self.llm)
        self.prompt = PromptTemplate(
            template="""
        You are an AI assistant answering questions from a YouTube video.

        Use ONLY the provided context as your source of information.

        Each context chunk has a timestamp like [MM:SS].

        Return STRICT JSON in this format:
        {{"segments": [
            {{
            "sentence": "string",
            "timestamp": "MM:SS"
            }}
        ]}}

        INSTRUCTIONS:
        - Break your answer into multiple sentences
        - Each sentence MUST have exactly ONE relevant timestamp
        - Extract the timestamp from the context
        - Rewrite the content in your own words
        - Keep it simple and clear
        - Do NOT add information not in context
        - Do NOT return anything outside JSON

        Context:
        {context}

        Question:
        {question}

        Answer:
        """,
        input_variables=["context", "question"])

    @traceable
    def get_retriever(self, video_id: str, k=10):
        return self.vector_service.get_retriever(
            video_id=video_id,
            k=k
        )

    def parse_output(self, output):
        try:
            result = json.loads(output)
        except json.JSONDecodeError as error:
            raise ValueError("LLM response was not valid JSON.") from error

        if not isinstance(result, dict) or not isinstance(result.get("segments"), list):
            raise ValueError("LLM response must contain a 'segments' list.")
        return result


    def ask(self, query: str, video_id: str):
        enhanced_docs = self.enhanced_retrieval(query=query, video_id=video_id)
        if not enhanced_docs:
            return {"segments": []}

        #BM25
        bm25 = BM25Service(enhanced_docs)
        keyword_docs = bm25.search(query=query, top_k=3)
        
        all_docs = enhanced_docs + keyword_docs * 2

        #Deduplicate
        seen = set()
        combined_docs = []

        for doc in all_docs:
            key = (doc.page_content, doc.metadata.get("timestamp"))
            if key not in seen:
                seen.add(key)
                combined_docs.append(doc)

        #Rerank
        final_docs = RerankerService.rerank(query, combined_docs)

        if not final_docs:
            return {"segments": []}
        top_k_docs = final_docs[:5]

        #Build context
        context = format_docs(top_k_docs)

        #Generate answer
        response = self.llm.invoke(
            self.prompt.format(
                context=context,
                question=query
            )
        )

        result = self.parse_output(QueryService.response_text(response.content))
        return self.ground_timestamps(result, top_k_docs)

    @staticmethod
    def ground_timestamps(result, docs):
        for segment in result["segments"]:
            if not isinstance(segment, dict) or not isinstance(
                segment.get("sentence"), str
            ):
                raise ValueError("Each answer segment must contain a sentence.")

            ranked_docs = RerankerService.rerank(segment["sentence"], docs)
            if not ranked_docs:
                raise ValueError("Could not match an answer to transcript context.")

            start_time = ranked_docs[0].metadata.get("start_time")
            if not isinstance(start_time, (int, float)):
                raise ValueError("Matched transcript chunk has no valid start time.")

            segment["timestamp"] = (
                f"{int(start_time // 60):02d}:{int(start_time % 60):02d}"
            )

        return result
    
    @traceable
    def enhanced_retrieval(self, query, video_id):
        rewritten = self.query_service.rewrite_query(query)

        #expand
        queries = self.query_service.expand_query(rewritten)
        all_docs = []

        #retrieve for each query
        for q in queries:
            docs = self.vector_service.search(q, video_id)
            all_docs.extend(docs)

        # deduplicate
        unique_docs = self.deduplicate_docs(all_docs)

        #rerank
        reranked = RerankerService.rerank(query, unique_docs)
        return reranked[:5]
    
    def deduplicate_docs(self, docs):
        seen = set()
        unique = []

        for doc in docs:
            key = doc.page_content

            if key not in seen:
                seen.add(key)
                unique.append(doc)

        return unique