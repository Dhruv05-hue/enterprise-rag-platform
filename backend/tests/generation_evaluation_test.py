
from app.evaluation.generation_evaluation import context_precision


def test_context_precision_perfect_ranking():
    score = context_precision(
        retrieved_ids=[36, 37, 40],
        relevant_chunks={36: 3, 37: 2, 40: 0}
    )

    assert score == 1.0


def test_context_precision_irrelevant_chunk_first():
    score = context_precision(
        retrieved_ids=[40, 36, 37],
        relevant_chunks={36: 3, 37: 3, 40: 0}
    )

    assert round(score, 4) == 0.5833


def test_context_precision_no_relevant_chunks():
    score = context_precision(
        retrieved_ids=[40, 42],
        relevant_chunks={36: 3, 37: 2}
    )

    assert score == 0.0


def test_context_precision_empty_results():
    score = context_precision(
        retrieved_ids=[],
        relevant_chunks={36: 3}
    )

    assert score == 0.0


def test_context_precision_at_k():
    score = context_precision(
        retrieved_ids=[36, 40, 37, 42],
        relevant_chunks={36: 3, 37: 3},
        k=2
    )

    assert score == 1.0



import json

from app.llm.llm_service import generate_response


CONTEXT_RECALL_SYSTEM_PROMPT = """
You are an evaluation judge for a Retrieval-Augmented Generation system.

Your task is to evaluate whether retrieved context contains the
information expressed in a reference answer.

Instructions:
1. Break the reference answer into independent, atomic factual claims.
2. Evaluate each claim against the retrieved context.
3. Mark supported=true only when the context provides sufficient evidence.
4. Do not use outside knowledge.
5. Do not assume missing information.
6. Paraphrases and semantically equivalent statements are acceptable.
7. Return every reference claim, including unsupported claims.

Return only valid JSON in this exact structure:

{
    "claims": [
        {
            "claim": "A factual claim",
            "supported": true
        }
    ]
}
"""


def context_recall(
    reference_answer: str,
    retrieved_context: str,
) -> float:

    if not reference_answer or not reference_answer.strip():
        raise ValueError("Reference answer cannot be empty.")

    if not retrieved_context or not retrieved_context.strip():
        return 0.0

    user_prompt = f"""
REFERENCE ANSWER:
{reference_answer}

RETRIEVED CONTEXT:
{retrieved_context}

Evaluate how many reference claims are supported by the context.
Return the requested JSON only.
"""

    response = generate_response(
        system_prompt=CONTEXT_RECALL_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.0,
        max_tokens=1024,
    )

    try:
        evaluation = json.loads(response)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Context recall judge returned invalid JSON."
        ) from exc

    claims = evaluation.get("claims")

    if not isinstance(claims, list) or not claims:
        raise ValueError("Judge returned no valid claims.")

    if any(
        not isinstance(claim, dict)
        or not isinstance(claim.get("claim"), str)
        or not claim["claim"].strip()
        or not isinstance(claim.get("supported"), bool)
        for claim in claims
    ):
        raise ValueError("Judge returned an invalid claim structure.")

    supported_count = sum(
        claim["supported"] for claim in claims
    )

    return supported_count / len(claims)



import pytest

import app.evaluation.generation_evaluation as evaluation


def test_context_recall_perfect_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return """
        {
            "claims": [
                {
                    "claim": "Employees receive 25 days of annual leave.",
                    "supported": true
                },
                {
                    "claim": "Leave must be requested 10 days in advance.",
                    "supported": true
                }
            ]
        }
        """

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.context_recall(
        reference_answer="Employees receive 25 days of annual leave and must request it 10 days in advance.",
        retrieved_context="Employees receive 25 days of annual leave. Requests must be submitted 10 days in advance."
    )

    assert score == 1.0


def test_context_recall_partial_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return """
        {
            "claims": [
                {
                    "claim": "Employees receive 25 days of annual leave.",
                    "supported": true
                },
                {
                    "claim": "Leave must be requested 10 days in advance.",
                    "supported": false
                }
            ]
        }
        """

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.context_recall(
        reference_answer="Employees receive 25 days of annual leave and must request it 10 days in advance.",
        retrieved_context="Employees receive 25 days of annual leave."
    )

    assert score == 0.5


def test_context_recall_empty_context():

    score = evaluation.context_recall(
        reference_answer="Employees receive 25 days of annual leave.",
        retrieved_context=""
    )

    assert score == 0.0


def test_context_recall_empty_reference():

    with pytest.raises(ValueError, match="Reference answer cannot be empty"):
        evaluation.context_recall(
            reference_answer="",
            retrieved_context="Employees receive 25 days of annual leave."
        )


def test_context_recall_invalid_json(monkeypatch):

    def mock_generate_response(**kwargs):
        return "This is not valid JSON"

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid JSON"):
        evaluation.context_recall(
            reference_answer="Employees receive 25 days of annual leave.",
            retrieved_context="Employees receive 25 days of annual leave."
        )


def test_context_recall_invalid_claim_structure(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"claims": [{"claim": "Annual leave is 25 days."}]}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid claim structure"):
        evaluation.context_recall(
            reference_answer="Employees receive 25 days of annual leave.",
            retrieved_context="Employees receive 25 days of annual leave."
        )



def test_faithfulness_perfect_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return """
        {
            "claims": [
                {
                    "claim": "Employees receive 25 days of annual leave.",
                    "supported": true
                },
                {
                    "claim": "Leave requests must be submitted 10 days in advance.",
                    "supported": true
                }
            ]
        }
        """

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.faithfulness(
        generated_answer=(
            "Employees receive 25 days of annual leave "
            "and must request it 10 days in advance."
        ),
        retrieved_context=(
            "Employees receive 25 days of annual leave. "
            "Leave requests must be submitted 10 days in advance."
        )
    )

    assert score == 1.0


def test_faithfulness_partial_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return """
        {
            "claims": [
                {
                    "claim": "Employees receive 25 days of annual leave.",
                    "supported": true
                },
                {
                    "claim": "Employees receive 10 days of sick leave.",
                    "supported": false
                }
            ]
        }
        """

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.faithfulness(
        generated_answer=(
            "Employees receive 25 days of annual leave "
            "and 10 days of sick leave."
        ),
        retrieved_context="Employees receive 25 days of annual leave."
    )

    assert score == 0.5


def test_faithfulness_empty_context():

    score = evaluation.faithfulness(
        generated_answer="Employees receive 25 days of annual leave.",
        retrieved_context=""
    )

    assert score == 0.0


def test_faithfulness_empty_answer():

    with pytest.raises(ValueError, match="Generated answer cannot be empty"):
        evaluation.faithfulness(
            generated_answer="",
            retrieved_context="Employees receive 25 days of annual leave."
        )


def test_faithfulness_invalid_json(monkeypatch):

    def mock_generate_response(**kwargs):
        return "Invalid JSON response"

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid JSON"):
        evaluation.faithfulness(
            generated_answer="Employees receive 25 days of annual leave.",
            retrieved_context="Employees receive 25 days of annual leave."
        )


def test_faithfulness_empty_claims(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"claims": []}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="no evaluable claims"):
        evaluation.faithfulness(
            generated_answer="Thank you.",
            retrieved_context="Employees receive 25 days of annual leave."
        )


def test_faithfulness_invalid_claim_structure(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"claims": [{"claim": "Annual leave is 25 days."}]}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid claim structure"):
        evaluation.faithfulness(
            generated_answer="Employees receive 25 days of annual leave.",
            retrieved_context="Employees receive 25 days of annual leave."
        )



def test_answer_relevancy_perfect_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"score": 1.0, "reason": "Directly answers the question."}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.answer_relevancy(
        question="How many annual leave days do employees receive?",
        generated_answer="Employees receive 25 annual leave days."
    )

    assert score == 1.0


def test_answer_relevancy_partial_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"score": 0.6, "reason": "Contains unnecessary information."}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.answer_relevancy(
        question="How many annual leave days do employees receive?",
        generated_answer=(
            "Employees receive 25 annual leave days. "
            "The company also provides travel reimbursement."
        )
    )

    assert score == 0.6


def test_answer_relevancy_zero_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"score": 0.0, "reason": "Completely unrelated answer."}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    score = evaluation.answer_relevancy(
        question="How many annual leave days do employees receive?",
        generated_answer="The company uses PostgreSQL."
    )

    assert score == 0.0


def test_answer_relevancy_empty_question():

    with pytest.raises(ValueError, match="Question cannot be empty"):
        evaluation.answer_relevancy(
            question="",
            generated_answer="Employees receive 25 annual leave days."
        )


def test_answer_relevancy_empty_answer():

    with pytest.raises(ValueError, match="Generated answer cannot be empty"):
        evaluation.answer_relevancy(
            question="How many annual leave days do employees receive?",
            generated_answer=""
        )


def test_answer_relevancy_invalid_score(monkeypatch):

    def mock_generate_response(**kwargs):
        return '{"score": 1.5, "reason": "Invalid score."}'

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid relevance score"):
        evaluation.answer_relevancy(
            question="How many annual leave days do employees receive?",
            generated_answer="Employees receive 25 annual leave days."
        )


def test_answer_relevancy_invalid_json(monkeypatch):

    def mock_generate_response(**kwargs):
        return "Invalid JSON response"

    monkeypatch.setattr(
        evaluation,
        "generate_response",
        mock_generate_response
    )

    with pytest.raises(ValueError, match="invalid JSON"):
        evaluation.answer_relevancy(
            question="How many annual leave days do employees receive?",
            generated_answer="Employees receive 25 annual leave days."
        )
