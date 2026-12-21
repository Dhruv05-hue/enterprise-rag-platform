
from app.llm.llm_service import generate_response


def main():

    system_prompt = """
    You are a helpful AI assistant.
    Answer questions clearly and accurately.
    """

    user_prompt = """
    What is Retrieval-Augmented Generation?
    Explain it in simple language.
    """

    answer = generate_response(
        system_prompt=system_prompt,
        user_prompt=user_prompt
    )

    print("\nGROQ RESPONSE:")
    print(answer)


if __name__ == "__main__":
    main()
