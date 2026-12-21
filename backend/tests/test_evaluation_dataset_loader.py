from evaluation_dataset_loader import load_evaluation_dataset

dataset = load_evaluation_dataset()

print("Total questions:", len(dataset))

document_9 = [item for item in dataset if item["document_id"] == 9]
document_10 = [item for item in dataset if item["document_id"] == 10]

print("Document 9 questions:", len(document_9))
print("Document 10 questions:", len(document_10))

assert len(dataset) == 28
assert len(document_9) == 3
assert len(document_10) == 25

print("\nEvaluation dataset validation passed!")