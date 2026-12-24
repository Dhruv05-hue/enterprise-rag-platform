
import json
import logging
from pathlib import Path

from app.database.session import SessionLocal
from app.evaluation.evaluation_runner import (
    evaluate_dataset,
    save_evaluation_report,
)


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "evaluation_dataset.json"


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    dataset = json.loads(
        DATASET_PATH.read_text(encoding="utf-8-sig")
    )

    db = SessionLocal()

    try:
        print("=" * 65)
        print("ENTERPRISE RAG PLATFORM — EVALUATION")
        print("=" * 65)
        print(f"Dataset questions: {len(dataset)}")
        print("Retrieval: Dense, BM25, Hybrid, Hybrid + Reranking")
        print("Answer generation and evaluation judges: Groq")
        print("Checkpoint resume: Enabled")
        print("=" * 65)

        report = evaluate_dataset(
            db=db,
            dataset=dataset,
            user_id=2,
            top_k=5,
            resume=True,
        )

        report_path = save_evaluation_report(report)

        print("\n" + "=" * 65)
        print("EVALUATION SUMMARY")
        print("=" * 65)

        print(
            f"Status: {report['status']}"
        )
        print(
            f"Completed questions: "
            f"{report['completed_questions']}/{report['total_questions']}"
        )

        print("\nRETRIEVAL METRICS")
        print(json.dumps(report["retrieval"], indent=4))

        print("\nGENERATION METRICS")
        print(json.dumps(report["generation"], indent=4))

        print(f"\nReport saved: {report_path}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
