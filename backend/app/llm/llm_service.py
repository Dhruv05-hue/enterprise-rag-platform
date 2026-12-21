
import json
from app.llm.answer_schema import ANSWER_SCHEMA
from groq import Groq

from app.core.config import settings


# Initialize the Groq client once when the module loads.
groq_client = Groq(
    api_key=settings.groq_api_key
)


def generate_response(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 1024
) -> str:

    if not system_prompt or not system_prompt.strip():
        raise ValueError("System prompt cannot be empty.")

    if not user_prompt or not user_prompt.strip():
        raise ValueError("User prompt cannot be empty.")

    response = groq_client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        temperature=temperature,
        max_tokens=max_tokens
    )

    answer = response.choices[0].message.content

    if not answer:
        raise RuntimeError("The LLM returned an empty response.")

    return answer.strip()


def generate_structured_response(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 1024
) -> dict:

    if not system_prompt or not system_prompt.strip():
        raise ValueError("System prompt cannot be empty.")

    if not user_prompt or not user_prompt.strip():
        raise ValueError("User prompt cannot be empty.")

    response = groq_client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "rag_answer",
                "strict": True,
                "schema": ANSWER_SCHEMA
            }
        },
        temperature=temperature,
        max_tokens=max_tokens
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError("The LLM returned an empty response.")

    return json.loads(content)

