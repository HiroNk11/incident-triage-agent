import json
import os


class OpenAIProvider:
    def __init__(self):
        if os.getenv("USE_REAL_LLM", "false") != "true":
            raise ValueError("Live API calls require USE_REAL_LLM=true")
        if os.getenv("LLM_PROVIDER", "openai") != "openai":
            raise ValueError("This MVP supports LLM_PROVIDER=openai")
        from openai import OpenAI
        api_key = os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
        if not api_key:
            raise ValueError("Set OPENAI_API_KEY (or legacy API_KEY) for live mode")
        self.client = OpenAI(api_key=api_key, timeout=45, max_retries=0)
        self.model = os.environ["LLM_MODEL"]

    def complete(self, messages: list, schemas: list, max_tokens: int) -> dict:
        options = {"tools": schemas, "parallel_tool_calls": False} if schemas else {}
        response = self.client.chat.completions.create(
            model=self.model, messages=messages,
            max_completion_tokens=max_tokens, **options,
        )
        message = response.choices[0].message
        return {"message": message.model_dump(exclude_none=True),
                "input_tokens": response.usage.prompt_tokens,
                "output_tokens": response.usage.completion_tokens}

    def complete_structured(self, messages: list, schema: dict, max_tokens: int) -> dict:
        response = self.client.chat.completions.create(
            model=self.model, messages=messages, max_completion_tokens=max_tokens,
            response_format={"type": "json_schema", "json_schema": {
                "name": "corrected_file", "strict": True, "schema": schema}},
        )
        return {"message": response.choices[0].message.model_dump(exclude_none=True),
                "input_tokens": response.usage.prompt_tokens,
                "output_tokens": response.usage.completion_tokens}


def request_reserve(messages: list, schemas: list) -> int:
    # Conservative UTF-8 byte estimate plus protocol overhead; not a billing guarantee.
    return len(json.dumps([messages, schemas], ensure_ascii=False).encode("utf-8")) + 2048
