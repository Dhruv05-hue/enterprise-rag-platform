
from app.ingestion.chunking_service import group_headings_with_content

sample_text = """
Contents

1. Introduction

This handbook explains company policies and employee responsibilities.

2. Working Hours

Employees follow a hybrid working schedule.

2.1 Standard Schedule

Employees generally work from Monday to Friday.

CHAPTER 3

Employee Benefits are explained in this chapter.

Appendix A

Employees can access their employment records through the HR portal.
"""

groups = group_headings_with_content(sample_text)

for index, group in enumerate(groups, start=1):
    print("=" * 60)
    print(f"GROUP {index}")
    print("=" * 60)
    print(group)

print("\nTotal groups:", len(groups))
