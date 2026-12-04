import json


class QueryService:
    def __init__(self, llm):
        self.llm = llm

    @staticmethod
    def response_text(content) -> str:
        if isinstance(content, str):
            return content

        if isinstance(content, list):
            text = "\n".join(
                item if isinstance(item, str) else item["text"]
                for item in content
                if isinstance(item, str)
                or (
                    isinstance(item, dict)
                    and isinstance(item.get("text"), str)
                )
            )
            if text:
                return text

        raise TypeError(
            f"Expected text content from the LLM, got {type(content).__name__}."
        )

    def rewrite_query(self, query: str) -> str:
        prompt = f"""
        Rewrite the query to be more specific and clear for semantic search.
        Original: {query}
        Rewritten:
        """

        response = self.llm.invoke(prompt)
        return self.response_text(response.content)
    
    def expand_query(self, query: str) -> list[str]:
        prompt = f"""
        Generate 3 alternative search queries for:
        "{query}"
        Return as a list.
        """
        response = self.llm.invoke(prompt)

        text = self.response_text(response.content)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None

        if isinstance(parsed, list) and all(
            isinstance(item, str) for item in parsed
        ):
            queries = [item.strip() for item in parsed if item.strip()]
        else:
            queries = [
                line.strip("- ").strip()
                for line in text.splitlines()
                if line.strip()
            ]

        return list(dict.fromkeys([query] + queries))