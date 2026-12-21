
from app.database.session import SessionLocal
from app.evaluation.evaluation_runner import (
    evaluate_dataset,
    save_evaluation_report
)
from evaluation_dataset_loader import load_evaluation_dataset


def main():

    db = SessionLocal()

    try:

        # Load evaluation dataset
        dataset = load_evaluation_dataset()

        print("Total evaluation questions:", len(dataset))

        # Run complete evaluation
        report = evaluate_dataset(
            db=db,
            dataset=dataset,
            top_k=2
        )

        # Display average results
        print("\n" + "=" * 70)
        print("FINAL RETRIEVAL EVALUATION RESULTS")
        print("=" * 70)

        for method, metrics in report["summary"].items():

            print(f"\n{method.upper()}")

            for metric_name, score in metrics.items():
                print(f"{metric_name}: {score:.4f}")

        # Save report once after evaluation
        report_path = save_evaluation_report(report)

        print(f"\nEvaluation report saved at: {report_path}")

        print("\nTotal questions evaluated:", report["total_questions"])

    finally:
        db.close()


if __name__ == "__main__":
    main()
