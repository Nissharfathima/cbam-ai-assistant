import re
import requests
import chromadb
import pymupdf
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

PDF_PATH = (
    BASE_DIR
    / "documents"
    / "EU_CBAM_Knowledge_Base_RAG_public.pdf"
)
FIRST_CONTENT_PAGE = 4
HEADER_PREFIX = "EU CBAM Combined Knowledge Base"
PAGE_LINE = re.compile(r"^Page \d+$")
SECTION_HEADING = re.compile(r"^(?:\d+|[A-Z])\.\d+\.\d+\s+\S")
PARENT_HEADING = re.compile(r"^(?:\d+|[A-Z])\.\d+\s+\S")



def extract_lines(pdf_path):
    lines = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            if page_number < FIRST_CONTENT_PAGE:
                continue

            for line in page.get_text("text").splitlines():
                line = line.strip()

                # Skip blank lines and the repeated page header
                if (
                    not line
                    or line.startswith(HEADER_PREFIX)
                    or PAGE_LINE.match(line)
                ):
                    continue

                lines.append({"page": page_number, "text": line})

    return lines

# "2.1.1 Sectors in scope" or "A.4.1 Fertilisers: ..."  -> starts a section
SECTION_HEADING = re.compile(r"^(?:\d+|[A-Z])\.\d+\.\d+\s+\S")

# "2.1 Goods and sectors covered" -> a parent heading (kept as context)
PARENT_HEADING = re.compile(r"^(?:\d+|[A-Z])\.\d+\s+\S")


def group_into_sections(lines):
    sections = []
    current = None
    parent = ""

    for line in lines:
        text = line["text"]

        if SECTION_HEADING.match(text):
            current = {
                "heading": text,
                "parent": parent,
                "page": line["page"],
                "lines": [],
            }
            sections.append(current)

        elif PARENT_HEADING.match(text):
            parent = text          # remember it, but don't put it in the body

        elif text.startswith(("Part ", "Appendix ")):
            continue               # part titles: noise between sections

        elif current is not None:
            current["lines"].append(line)

    return sections

def split_section(section, max_chars=1500):
    parts = []
    current_part = []
    size = 0

    for line in section["lines"]:
        # Start a new part if adding this line would exceed the limit
        if current_part and size + len(line["text"]) > max_chars:
            parts.append(current_part)
            current_part = []
            size = 0

        current_part.append(line)
        size += len(line["text"]) + 1     # +1 for the newline

    if current_part:
        parts.append(current_part)

    return parts     

def create_chunks(sections, max_chars=1500):
    chunks = []

    for section in sections:
        heading = section["heading"]
        section_id = heading.split()[0]            # "2.1.1"
        parts = split_section(section, max_chars)

        for part_number, part in enumerate(parts, start=1):
            body = "\n".join(line["text"] for line in part)

            header = f"{section['parent']}\n{heading}" if section["parent"] else heading

            chunks.append({
                "chunk_index": len(chunks),
                "section_id": section_id,
                "section_title": heading,
                "part": part_number,
                "page": part[0]["page"],           # page where this part starts
                "text": f"{header}\n{body}",
            })

    return chunks                      # empty section -> no parts -> no chunk

def embed_and_store(chunks):
    if not chunks:
        print("No chunks to store.")
        return

    # Connect to Ollama
    ollama_url = "http://localhost:11434/api/embed"

    # Connect to local ChromaDB
    client = chromadb.PersistentClient(
        path=str(BASE_DIR / "vector_store")
    )

    # Start fresh so chunks from previously ingested documents don't linger
    try:
        client.delete_collection("cbam_documents")
        print("Cleared existing collection: cbam_documents")
    except Exception:
        pass  # collection didn't exist yet

    collection = client.get_or_create_collection(
        name="cbam_documents",
        embedding_function=None
    )

    batch_size = 16
    total_chunks = len(chunks)

    for start in range(0, total_chunks, batch_size):
        batch = chunks[start:start + batch_size]

        texts = [chunk["text"] for chunk in batch]

        # Generate embeddings using Ollama
        response = requests.post(
            ollama_url,
            json={
                "model": "nomic-embed-text",
                "input": texts
            },
            timeout=120
        )

        response.raise_for_status()

        embeddings = response.json()["embeddings"]

        # Store chunks and embeddings in ChromaDB
        ids = [
            f"{PDF_PATH.stem}-chunk-{start + i}"
            for i in range(len(batch))
        ]

        metadatas = [
            {
                "source": PDF_PATH.name,
                "page": chunk["page"],
                "chunk_index": chunk["chunk_index"],
                "section_id": chunk["section_id"],
                "section_title": chunk["section_title"],
                "part": chunk["part"],
            }
            for chunk in batch
        ]

        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas
        )

        print(
            f"Stored {min(start + batch_size, total_chunks)}"
            f" / {total_chunks} chunks"
        )

    print("Embedding and storage completed!")
    print("Total chunks stored:", total_chunks)
    print("Vector database:", BASE_DIR / "vector_store")



def main():
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
        print("Please check the PDF filename and documents folder.")
        return

    lines = extract_lines(PDF_PATH)
    sections = group_into_sections(lines)
    chunks = create_chunks(sections)

    print("PDF extraction completed!")
    print("Lines extracted:", len(lines))
    print("Sections found:", len(sections))
    print("Chunks created:", len(chunks))

    # Temporary check: the "six sectors" section should be clean
    for c in chunks:
        if c["section_id"] == "2.1.1":
            print("\n--- Section 2.1.1 ---")
            print(c["text"])

    embed_and_store(chunks)

    for index, chunk in enumerate(chunks[:3], start=1):
        print(f"\n--- Chunk {index}, Page {chunk['page']} ---")
        print(chunk["text"][:300])


if __name__ == "__main__":
    main()
