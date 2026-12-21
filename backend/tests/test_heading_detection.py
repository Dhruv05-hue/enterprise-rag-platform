
from app.ingestion.chunking_service import is_heading

test_cases = [
    ("1. Introduction", True),
    ("1.1 Eligibility", True),
    ("2. Working Hours", True),
    ("10.2 Document Control", True),
    ("Appendix A", True),
    ("Appendix B - Forms", True),
    ("CHAPTER 1", True),
    ("Chapter 2: Policies", True),
    ("Contents", True),
    ("This is normal paragraph content.", False),
    ("Employees must follow company policies.", False),
    ("working hours are flexible.", False),
]

for line, expected in test_cases:
    actual = is_heading(line)

    print(f"{'PASS' if actual == expected else 'FAIL'}: {line}")

    assert actual == expected, (
        f"Expected {expected}, got {actual} for: {line}"
    )

print("\nAll heading detection tests passed!")
