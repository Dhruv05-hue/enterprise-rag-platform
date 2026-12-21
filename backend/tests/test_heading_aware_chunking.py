
from app.ingestion.chunking_service import (
    recursive_character_chunking
)

sample_text = """
2. Working Hours

Northstar Technologies follows a hybrid working model. Employees are expected to coordinate their working schedules with their managers while ensuring that customer requirements and team responsibilities are fulfilled. The company encourages employees to maintain a healthy work-life balance and communicate schedule changes in advance.

2.1 Standard schedule

The standard office schedule is Monday to Friday, from 09:00 to 17:30 local office time, including a 30-minute unpaid lunch break. Full-time employees are expected to complete 40 working hours per week.

3. Leave and Public Holidays

Leave is administered through the PeopleHub portal.
"""

chunks = recursive_character_chunking(
    text=sample_text,
    chunk_size=200,
    chunk_overlap=30
)

for index, chunk in enumerate(chunks, start=1):

    print("\n" + "=" * 70)
    print(f"CHUNK {index} | Characters: {len(chunk)}")
    print("=" * 70)

    print(chunk)

# Validation
assert all(len(chunk) <= 200 for chunk in chunks)

assert any(
    chunk.startswith("2. Working Hours")
    for chunk in chunks
)

assert any(
    chunk.startswith("2.1 Standard schedule")
    for chunk in chunks
)

assert any(
    chunk.startswith("3. Leave and Public Holidays")
    for chunk in chunks
)

print("\nAll integration tests passed!")
