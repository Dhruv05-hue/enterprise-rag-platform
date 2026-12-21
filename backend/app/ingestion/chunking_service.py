import re

import re




def fixed_size_chunking(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size")

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


def split_text_by_separator(
    text: str,
    separator: str
) -> list[str]:

    if separator == "":
        return list(text)

    return [
        part.strip()
        for part in text.split(separator)
        if part.strip()
    ]



def merge_splits(
    splits: list[str],
    separator: str,
    chunk_size: int,
    chunk_overlap: int = 50
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be between 0 and chunk_size")

    chunks = []
    current_chunk = ""

    for split in splits:

        if not current_chunk:
            current_chunk = split
            continue

        candidate = current_chunk + separator + split

        if len(candidate) <= chunk_size:
            current_chunk = candidate

        else:
            chunks.append(current_chunk)

            # Get overlap without cutting a word
            overlap_text = get_sentence_aware_overlap(
                current_chunk,
                chunk_overlap
            )

            # Reduce overlap by complete words if necessary
            while (
                overlap_text
                and len(overlap_text + separator + split) > chunk_size
            ):
                boundary = next(
                    (
                        i for i, char in enumerate(overlap_text)
                        if char.isspace()
                    ),
                    None
                )

                if boundary is None:
                    overlap_text = ""
                else:
                    overlap_text = overlap_text[boundary + 1:].lstrip()

            if overlap_text:
                current_chunk = overlap_text + separator + split
            else:
                current_chunk = split

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def split_recursive(
    current_text: str,
    separator_index: int,
    separators: list[str],
    chunk_size: int,
    chunk_overlap: int
) -> list[str]:

    current_text = current_text.strip()

    if len(current_text) <= chunk_size:
        return [current_text] if current_text else []

    if separator_index >= len(separators):
        return fixed_size_chunking(
            current_text,
            chunk_size=chunk_size,
            overlap=0
        )

    separator = separators[separator_index]

    parts = split_text_by_separator(
        current_text,
        separator
    )

    final_chunks = []
    good_splits = []

    for part in parts:

        if len(part) <= chunk_size:
            good_splits.append(part)

        else:
            if good_splits:
                final_chunks.extend(
                    merge_splits(
                        good_splits,
                        separator,
                        chunk_size,
                        chunk_overlap
                    )
                )

                good_splits = []

            final_chunks.extend(
                split_recursive(
                    part,
                    separator_index + 1,
                    separators,
                    chunk_size,
                    chunk_overlap
                )
            )

    if good_splits:
        final_chunks.extend(
            merge_splits(
                good_splits,
                separator,
                chunk_size,
                chunk_overlap
            )
        )

    return final_chunks


import re



def is_heading(line: str) -> bool:
    line = line.strip()

    if not line:
        return False

    # 1. Numbered headings: 1. Introduction, 1.1 Eligibility
    numbered_heading = re.match(
        r"^\d+(?:\.\d+)*\.?\s+[A-Z]",
        line
    )

    if numbered_heading:
        return True

    # 2. Appendix headings: Appendix A, Appendix B
    appendix_heading = re.match(
        r"^appendix(?:\s+[A-Z0-9]+)?\b",
        line,
        re.IGNORECASE
    )

    if appendix_heading:
        return True

    # 3. Chapter headings: CHAPTER 1, Chapter 2
    chapter_heading = re.match(
        r"^chapter\s+\d+\b",
        line,
        re.IGNORECASE
    )

    if chapter_heading:
        return True

    # 4. Contents heading
    if re.fullmatch(r"contents", line, re.IGNORECASE):
        return True

    return False




def group_headings_with_content(text: str) -> list[str]:

    lines = text.splitlines()

    groups = []
    current_group = []

    for line in lines:

        if is_heading(line):

            if current_group:
                group_text = "\n".join(current_group).strip()

                if group_text:
                    groups.append(group_text)

            current_group = [line]

        else:
            current_group.append(line)

    if current_group:
        group_text = "\n".join(current_group).strip()

        if group_text:
            groups.append(group_text)

    # Attach isolated parent headings to their first subsection
    merged_groups = []
    index = 0

    while index < len(groups):

        current = groups[index]

        current_lines = [
            line.strip()
            for line in current.splitlines()
            if line.strip()
        ]

        # Check whether this group contains only a heading
        if len(current_lines) == 1 and is_heading(current_lines[0]):

            parent_match = re.match(
                r"^(\d+)\.?\s+",
                current_lines[0]
            )

            if parent_match and index + 1 < len(groups):

                parent_number = parent_match.group(1)

                next_heading = groups[index + 1].splitlines()[0].strip()

                # Check whether the next heading is a subsection
                if re.match(
                    rf"^{re.escape(parent_number)}\.\d+(?:\.\d+)*\.?\s+",
                    next_heading
                ):
                    groups[index + 1] = (
                        current + "\n\n" + groups[index + 1]
                    )

                    index += 1
                    continue

        merged_groups.append(current)
        index += 1

    return merged_groups


def split_heading_group(
    group: str,
    chunk_size: int,
    chunk_overlap: int
) -> list[str]:

    lines = group.splitlines()

    # Find the first non-empty line
    first_content_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.strip()
        ),
        None
    )

    if first_content_index is None:
        return []

    heading = lines[first_content_index].strip()

    # If the first line is not a heading,
    # use the normal recursive splitter.
    if not is_heading(heading):
        return split_recursive(
            group,
            separator_index=0,
            separators=["\n\n", "\n", ". ", " ", ""],
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

    # Everything after the heading is the body
    body = "\n".join(
        lines[first_content_index + 1:]
    ).strip()

    # Handle a heading without any body
    if not body:
        return [heading]

    # Calculate the available space for the first body chunk
    available_size = chunk_size - len(heading) - 2

    if available_size <= 0:
        raise ValueError(
            "Heading is too long for the configured chunk size."
        )

    separators = ["\n\n", "\n", ". ", " ", ""]

    # Split the body using the existing recursive logic
    body_chunks = split_recursive(
        body,
        separator_index=0,
        separators=separators,
        chunk_size=available_size,
        chunk_overlap=chunk_overlap
    )

    if not body_chunks:
        return [heading]

    # Attach the heading to the first body chunk
    body_chunks[0] = heading + "\n\n" + body_chunks[0]

    return body_chunks




def recursive_character_chunking(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "chunk_overlap must be between 0 and chunk_size"
        )

    # Step 1: Identify logical heading groups
    groups = group_headings_with_content(text)

    final_chunks = []

    # Step 2: Process each group
    for group in groups:

        # Find the first non-empty line
        first_line = next(
            (
                line.strip()
                for line in group.splitlines()
                if line.strip()
            ),
            ""
        )

        # Step 3: Protect numbered headings
        if is_heading(first_line):

            group_chunks = split_heading_group(
                group=group,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap
            )

        else:
            # Step 4: Normal recursive splitting
            group_chunks = split_recursive(
                group,
                separator_index=0,
                separators=["\n\n", "\n", ". ", " ", ""],
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap
            )

        final_chunks.extend(group_chunks)

    return final_chunks





def get_word_boundary_overlap(
    text: str,
    overlap_size: int
) -> str:

    if overlap_size <= 0 or not text:
        return ""

    if len(text) <= overlap_size:
        return text

    start = len(text) - overlap_size

    # Check whether extraction starts inside a word
    if not text[start - 1].isspace() and not text[start].isspace():

        # Move forward until the incomplete word ends
        while start < len(text) and not text[start].isspace():
            start += 1

    return text[start:].lstrip()



def get_sentence_aware_overlap(
    text: str,
    overlap_size: int
) -> str:

    if overlap_size <= 0 or not text:
        return ""

    if len(text) <= overlap_size:
        return text

    # Find the most recent sentence boundary
    boundary_positions = [
        text.rfind(". "),
        text.rfind("? "),
        text.rfind("! ")
    ]

    latest_boundary = max(boundary_positions)

    if latest_boundary != -1:
        sentence = text[latest_boundary + 2:].strip()

        if sentence:
            return sentence

    # Fall back to word-boundary overlap
    return get_word_boundary_overlap(text, overlap_size)
