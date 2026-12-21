
# from app.ingestion.text_cleaner import clean_extracted_text

# sample_text = """
#     Annual Leave Policy


#     Employees     receive 20 days of annual leave.


#     Sick Leave Policy

#     Employees must inform their manager.
# """

# cleaned_text = clean_extracted_text(sample_text)

# print("BEFORE:")
# print(repr(sample_text))

# print("\nAFTER:")
# print(repr(cleaned_text))

from app.ingestion.chunking_service import fixed_size_chunking

text = "Artificial intelligence is transforming businesses. " * 30

chunks = fixed_size_chunking(
    text,
    chunk_size=100,
    overlap=20
)

print("Total chunks:", len(chunks))

for index, chunk in enumerate(chunks, start=1):
    print(f"\nChunk {index}:")
    print(chunk)
    print("Length:", len(chunk))
