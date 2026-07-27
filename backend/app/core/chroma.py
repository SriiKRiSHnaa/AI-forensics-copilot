import logging
from typing import List, Dict, Any
from app.core.config import settings

logger = logging.getLogger(__name__)

_chroma_client = None

def get_chroma_client():
    """
    Returns singleton instance of Chroma HTTP client.
    """
    global _chroma_client
    if _chroma_client is None:
        try:
            import chromadb
            _chroma_client = chromadb.HttpClient(
                host=settings.CHROMA_HOST,
                port=settings.CHROMA_PORT
            )
        except Exception as e:
            logger.warning(f"Could not connect to Chroma DB at {settings.CHROMA_HOST}:{settings.CHROMA_PORT}: {e}")
            _chroma_client = None
    return _chroma_client


def chunk_text(text: str, chunk_size: int = 250, overlap: int = 50) -> List[Dict[str, Any]]:
    """
    Splits text into line-aware chunks with sliding window overlap.
    Returns list of dicts with text snippet, start_line, and end_line.
    """
    lines = text.splitlines()
    if not lines:
        return []

    chunks = []
    current_chunk_words: List[str] = []
    current_start_line = 1
    current_line_count = 0

    for i, line in enumerate(lines, start=1):
        words = line.split()
        current_chunk_words.extend(words)
        current_line_count += 1

        if len(current_chunk_words) >= chunk_size or i == len(lines):
            chunk_str = " ".join(current_chunk_words)
            if chunk_str.strip():
                chunks.append({
                    "text": chunk_str,
                    "start_line": current_start_line,
                    "end_line": i
                })
            # Reset with overlap
            overlap_words = current_chunk_words[-overlap:] if overlap < len(current_chunk_words) else []
            current_chunk_words = list(overlap_words)
            current_start_line = i

    return chunks


def embed_document_chunks(case_id: int, document_id: int, filename: str, text: str) -> int:
    """
    Chunks document text and embeds into Chroma collection `case_{case_id}`.
    Returns the number of embedded chunks.
    """
    chunks = chunk_text(text)
    if not chunks:
        return 0

    client = get_chroma_client()
    if not client:
        logger.warning(f"Chroma client unavailable. Skipping embedding for doc {document_id}.")
        return 0

    try:
        collection_name = f"case_{case_id}"
        collection = client.get_or_create_collection(name=collection_name)

        documents_list = []
        metadatas_list = []
        ids_list = []

        for idx, item in enumerate(chunks):
            chunk_id = f"doc_{document_id}_chunk_{idx}"
            documents_list.append(item["text"])
            metadatas_list.append({
                "document_id": document_id,
                "filename": filename,
                "chunk_index": idx,
                "start_line": item["start_line"],
                "end_line": item["end_line"]
            })
            ids_list.append(chunk_id)

        collection.upsert(
            documents=documents_list,
            metadatas=metadatas_list,
            ids=ids_list
        )

        logger.info(f"Successfully embedded {len(chunks)} chunks for document '{filename}' in Chroma collection '{collection_name}'.")
        return len(chunks)
    except Exception as e:
        logger.error(f"Error embedding document chunks into Chroma: {e}")
        return 0


def search_document_embeddings(case_id: int, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Queries Chroma collection `case_{case_id}` for vector similarity search matching `query`.
    """
    client = get_chroma_client()
    if not client:
        return []

    try:
        collection_name = f"case_{case_id}"
        collection = client.get_or_create_collection(name=collection_name)

        results = collection.query(
            query_texts=[query],
            n_results=top_k
        )

        formatted_results = []
        if results and "documents" in results and results["documents"]:
            docs = results["documents"][0]
            metas = results["metadatas"][0] if "metadatas" in results and results["metadatas"] else []
            distances = results["distances"][0] if "distances" in results and results["distances"] else []

            for idx in range(len(docs)):
                meta = metas[idx] if idx < len(metas) else {}
                dist = distances[idx] if idx < len(distances) else 0.0
                formatted_results.append({
                    "document_id": meta.get("document_id"),
                    "filename": meta.get("filename", "unknown"),
                    "chunk_index": meta.get("chunk_index"),
                    "start_line": meta.get("start_line"),
                    "end_line": meta.get("end_line"),
                    "text": docs[idx],
                    "score": round(1.0 / (1.0 + float(dist)), 4) if dist else 1.0
                })

        return formatted_results
    except Exception as e:
        logger.warning(f"Chroma similarity query failed for case {case_id}: {e}")
        return []
