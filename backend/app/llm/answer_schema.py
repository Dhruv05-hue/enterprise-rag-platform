
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string"
        },
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "document_id": {
                        "type": "integer"
                    },
                    "chunk_id": {
                        "type": "integer"
                    },
                    "page_number": {
                        "type": ["integer", "null"]
                    }
                },
                "required": [
                    "document_id",
                    "chunk_id",
                    "page_number"
                ],
                "additionalProperties": False
            }
        },
        "insufficient_context": {
            "type": "boolean"
        }
    },
    "required": [
        "answer",
        "citations",
        "insufficient_context"
    ],
    "additionalProperties": False
}
