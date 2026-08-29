from dotenv import load_dotenv

load_dotenv()

from .pipeline import (
    build_database,
    data_quality_report,
)
from .query_agent import QueryAgent


DEMO_QUESTIONS = [
    "What was our total recognized revenue in USD for paid invoices in 2024?",
    "Which region has the highest average MRR per account?",
    "How much have we given back in refunds?",
    "What's the churn rate among Enterprise accounts vs Starter?",
    "List the top 5 accounts by revenue, and flag any with CSAT <= 2.",
    "How many invoices are stuck in pending/failed and what's the exposed $?",
]


def main():

    print("Building CloudNova analytics model...\n")

    db = build_database()

    print(
        data_quality_report(db)
    )

    agent = QueryAgent(db)

    print("\n=== CloudNova Analytics Demo ===")

    for question in DEMO_QUESTIONS:

        print(
            f"\nQ: {question}"
        )

        try:

            result = agent.ask(
                question
            )

            print(
                f"A: {result.answer}"
            )

            print(
                "\nGenerated SQL:"
            )

            print(
                result.sql
            )

            if result.assumptions:

                print(
                    "\nAssumptions:"
                )

                for assumption in result.assumptions:
                    print(
                        f"- {assumption}"
                    )

        except Exception as exc:

            print(
                f"ERROR: {exc}"
            )


if __name__ == "__main__":
    main()