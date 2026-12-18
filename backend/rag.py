from io import BytesIO
from pathlib import Path
from typing import Any
import uuid

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.tools import tool
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_openai import OpenAIEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sqlalchemy import create_engine

from config import Settings, get_settings


_vector_store: PGVector | None = None


def get_text_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=80,
        length_function=len,
        is_separator_regex=False,
    )


def _build_embeddings(settings: Settings) -> Embeddings:
    if settings.llm_provider == "google":
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY no está configurada.")
        return GoogleGenerativeAIEmbeddings(
            model=settings.google_embedding_model,
            google_api_key=settings.google_api_key,
        )

    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY no está configurada.")
    return OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        api_key=settings.openai_api_key,
    )


def get_vector_store() -> PGVector:
    global _vector_store
    if _vector_store is not None:
        return _vector_store

    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL no está configurada.")

    embeddings = _build_embeddings(settings)
    engine = create_engine(
        settings.sqlalchemy_database_url,
        pool_pre_ping=True,
        connect_args={"prepare_threshold": 0},
    )

    try:
        _vector_store = PGVector(
            embeddings=embeddings,
            collection_name=settings.pgvector_collection,
            connection=engine,
            use_jsonb=True,
            create_extension=True,
        )
    except Exception:
        _vector_store = PGVector(
            embeddings=embeddings,
            collection_name=settings.pgvector_collection,
            connection=engine,
            use_jsonb=True,
            create_extension=False,
        )

    return _vector_store


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(part.strip() for part in pages if part.strip())
    if suffix in {".txt", ".md", ".markdown", ""}:
        return content.decode("utf-8", errors="replace").strip()
    raise ValueError(f"Formato no soportado ({suffix}). Usa archivos .txt, .md o .pdf.")


def build_chunk_ids(chunks: list[Document]) -> list[str]:
    ids: list[str] = []
    for index, chunk in enumerate(chunks):
        source = str(chunk.metadata.get("source", "desconocida"))
        raw_key = f"{source}::{index}::{chunk.page_content}"
        ids.append(str(uuid.uuid5(uuid.NAMESPACE_URL, raw_key)))
    return ids


def ingest_documents(documents: list[Document]) -> int:
    if not documents:
        return 0
    splitter = get_text_splitter()
    normalized_docs: list[Document] = []
    for doc in documents:
        text = doc.page_content.strip()
        if not text:
            continue
        metadata = dict(doc.metadata)
        if not metadata.get("source"):
            metadata["source"] = "documento-moodify"
        normalized_docs.append(Document(page_content=text, metadata=metadata))

    if not normalized_docs:
        return 0

    chunks = splitter.split_documents(normalized_docs)
    if not chunks:
        return 0

    vector_store = get_vector_store()
    ids = build_chunk_ids(chunks)
    vector_store.add_documents(chunks, ids=ids)
    return len(chunks)


def ingest_text(
    text: str,
    source: str,
    extra_metadata: dict[str, Any] | None = None,
) -> int:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("El contenido del documento está vacío.")
    metadata: dict[str, Any] = {"source": source.strip() or "documento-moodify"}
    if extra_metadata:
        metadata.update(extra_metadata)
    return ingest_documents([Document(page_content=cleaned, metadata=metadata)])


def ingest_file_bytes(
    filename: str,
    content: bytes,
    source: str | None = None,
) -> int:
    text = extract_text_from_bytes(filename=filename, content=content)
    resolved_source = (source or Path(filename).name).strip() or "documento-subido"
    return ingest_text(text=text, source=resolved_source, extra_metadata={"filename": filename})


@tool
def buscar_conocimiento_musical(consulta: str) -> str:
    """Busca en la base de conocimiento vectorial de Moodify perfiles emocionales, valencia, energía, géneros y guías de curaduría musical."""
    vector_store = get_vector_store()
    results = vector_store.similarity_search(consulta, k=4)
    if not results:
        return "No se encontraron pasajes relevantes en la base de conocimiento musical."

    passages: list[str] = []
    for idx, doc in enumerate(results, start=1):
        source = str(doc.metadata.get("source", "desconocida"))
        passages.append(
            f"Resultado {idx} [Fuente: {source}]\n{doc.page_content.strip()}"
        )
    return "\n\n---\n\n".join(passages)
