

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.ingestion import embedding_service


mock_model = MagicMock()


@pytest.fixture(autouse=True)
def reset_mock():
    mock_model.reset_mock()

    with patch.object(
        embedding_service,
        "embedding_model",
        mock_model
    ):
        yield

# --------------------------------------------------
# generate_embedding() tests
# --------------------------------------------------

def test_generate_embedding_success():
    mock_model.encode.return_value = np.array([0.1, 0.2, 0.3])

    result = embedding_service.generate_embedding("Hello world")

    assert result == [0.1, 0.2, 0.3]

    mock_model.encode.assert_called_once_with(
        "passage: Hello world",
        normalize_embeddings=True,
        convert_to_numpy=True
    )


def test_generate_embedding_query_prefix():
    mock_model.encode.return_value = np.array([0.1, 0.2])

    embedding_service.generate_embedding(
        "Find relevant documents",
        text_type="query"
    )

    assert mock_model.encode.call_args.args[0] == (
        "query: Find relevant documents"
    )


@pytest.mark.parametrize("text", ["", "   ", "\n"])
def test_generate_embedding_rejects_empty_text(text):
    with pytest.raises(ValueError, match="Text cannot be empty"):
        embedding_service.generate_embedding(text)


def test_generate_embedding_rejects_invalid_text_type():
    with pytest.raises(ValueError, match="text_type"):
        embedding_service.generate_embedding(
            "Hello",
            text_type="invalid"
        )


# --------------------------------------------------
# calculate_similarity() tests
# --------------------------------------------------

def test_calculate_similarity_identical_vectors():
    result = embedding_service.calculate_similarity(
        [1.0, 0.0],
        [1.0, 0.0]
    )

    assert result == pytest.approx(1.0)


def test_calculate_similarity_different_vectors():
    result = embedding_service.calculate_similarity(
        [1.0, 0.0],
        [0.0, 1.0]
    )

    assert result == pytest.approx(0.0)


def test_calculate_similarity_rejects_different_dimensions():
    with pytest.raises(ValueError, match="same dimensions"):
        embedding_service.calculate_similarity(
            [1.0, 0.0],
            [1.0, 0.0, 0.5]
        )


# --------------------------------------------------
# generate_embeddings() tests
# --------------------------------------------------

def test_generate_embeddings_success():
    mock_model.encode.return_value = np.array([
        [0.1, 0.2],
        [0.3, 0.4]
    ])

    result = embedding_service.generate_embeddings(
        ["First document", "Second document"]
    )

    assert result == [
        [0.1, 0.2],
        [0.3, 0.4]
    ]

    mock_model.encode.assert_called_once_with(
        [
            "passage: First document",
            "passage: Second document"
        ],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True
    )


def test_generate_embeddings_query_prefix():
    mock_model.encode.return_value = np.array([
        [0.1, 0.2]
    ])

    embedding_service.generate_embeddings(
        ["Search this"],
        text_type="query"
    )

    assert mock_model.encode.call_args.args[0] == [
        "query: Search this"
    ]


def test_generate_embeddings_empty_list():
    result = embedding_service.generate_embeddings([])

    assert result == []
    mock_model.encode.assert_not_called()


def test_generate_embeddings_rejects_invalid_type():
    with pytest.raises(ValueError, match="text_type"):
        embedding_service.generate_embeddings(
            ["Hello"],
            text_type="invalid"
        )


@pytest.mark.parametrize(
    "texts",
    [
        [""],
        ["First document", "   "],
        ["\n"]
    ]
)
def test_generate_embeddings_rejects_empty_values(texts):
    with pytest.raises(ValueError, match="empty values"):
        embedding_service.generate_embeddings(texts)
