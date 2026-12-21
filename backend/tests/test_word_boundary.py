
from app.ingestion.chunking_service import recursive_character_chunking

text = """
Artificial intelligence is transforming healthcare.

Machine learning helps computers identify patterns
and make predictions from medical data.

Deep learning supports medical image recognition
and assists healthcare professionals.

Natural language processing helps analyse
medical reports and clinical documentation.
"""

chunks = recursive_character_chunking(
    text,
    chunk_size=100,
    chunk_overlap=25
)

for index, chunk in enumerate(chunks, start=1):
    print(f"\nChunk {index}")
    print(chunk)
    print("Length:", len(chunk))

print("\nTotal chunks:", len(chunks))
print("Maximum chunk length:", max(map(len, chunks), default=0))
