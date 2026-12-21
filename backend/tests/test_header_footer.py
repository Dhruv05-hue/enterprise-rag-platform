
from app.ingestion.header_footer_cleaner import (
    normalize_boundary_line,
    find_repeated_lines,
    remove_repeated_lines
)


# Simulate pages from a PDF
pages = [
    {
        "page_number": 1,
        "text": "Company ABC\nEmployee Handbook\nCompany ABC | Page 1 of 15"
    },
    {
        "page_number": 2,
        "text": "Working Hours\nEmployees work five days a week.\nCompany ABC | Page 2 of 15"
    },
    {
        "page_number": 3,
        "text": "Leave Policy\nEmployees receive annual leave.\nCompany ABC | Page 3 of 15"
    },
    {
        "page_number": 4,
        "text": "Payroll Policy\nSalary is paid monthly.\nCOMPANY ABC | PAGE 4 OF 15"
    },
    {
        "page_number": 5,
        "text": "Security Policy\nEmployees must protect company data.\nCompany ABC | Page 5 of 15"
    }
]


print("STEP 1: Testing normalization")

for page in pages:
    footer = page["text"].splitlines()[-1]
    print("Original:", footer)
    print("Normalized:", normalize_boundary_line(footer))
    print("-" * 50)


print("\nSTEP 2: Detecting repeated boundary lines")

repeated_lines = find_repeated_lines(
    pages=pages,
    frequency_threshold=0.6,
    boundary_lines=2
)

print("Detected repeated patterns:")

for line in repeated_lines:
    print(line)


print("\nSTEP 3: Removing repeated boundary lines")

cleaned_pages = remove_repeated_lines(
    pages=pages,
    repeated_lines=repeated_lines,
    boundary_lines=2
)

for page in cleaned_pages:
    print(f"\nPage {page['page_number']}:")
    print(page["text"])


print("\nSTEP 4: Validating results")

all_footers_removed = all(
    "Page " not in page["text"]
    and "PAGE " not in page["text"]
    for page in cleaned_pages
)

all_content_preserved = all(
    page["text"].strip()
    for page in cleaned_pages
)

print("All footers removed:", all_footers_removed)
print("All normal content preserved:", all_content_preserved)

assert all_footers_removed, "Some footers were not removed."
assert all_content_preserved, "Some normal content was removed."

print("\nAll tests passed!")
