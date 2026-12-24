import json
from pathlib import Path


DATASET_PATH = Path(__file__).resolve().parent / "evaluation_dataset.json"


def load_evaluation_dataset():

    with open(DATASET_PATH, "r", encoding="utf-8-sig") as file: 
        dataset = json.load(file)

    for item in dataset:
        item["relevant_chunks"] = {
            int(chunk_id): relevance
            for chunk_id, relevance in item["relevant_chunks"].items()
        }

    return dataset