
import json

from app.llm.llm_service import generate_structured_response
from app.llm.prompt_builder import SYSTEM_PROMPT, build_user_prompt


def main():

    question = "How many annual leave days does a full-time employee receive?"

    context = """
    SOURCE 1
    Document ID: 10
    Chunk ID: 162
    Page Number: 6

    Content:
    A full-time employee receives 25 paid annual-leave
    days for each complete calendar year.
    """

    user_prompt = build_user_prompt(
        question=question,
        context=context
    )

    result = generate_structured_response(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt
    )

    print("\nSTRUCTURED RAG RESPONSE:")
    print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()
