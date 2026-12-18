from contextlib import asynccontextmanager
import uuid

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import get_thread_messages, initialize_agent, invoke_moodify_agent
from auth import AuthenticatedUser, get_current_user
from config import get_settings
from db import close_pool, ensure_app_tables, ensure_user_thread, get_thread_owner, list_user_threads
from rag import ingest_file_bytes, ingest_text


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    sources: list[str]


class ThreadSummary(BaseModel):
    thread_id: str
    title: str
    created_at: str
    updated_at: str


class MessageItem(BaseModel):
    role: str
    content: str
    sources: list[str]


class ThreadHistoryResponse(BaseModel):
    thread_id: str
    messages: list[MessageItem]


class KnowledgeUploadResponse(BaseModel):
    source: str
    chunks_indexed: int
    message: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    await run_in_threadpool(ensure_app_tables)
    await run_in_threadpool(initialize_agent)
    try:
        yield
    finally:
        await run_in_threadpool(close_pool)


settings = get_settings()

app = FastAPI(
    title="Moodify LangChain Cloud API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Moodify LangChain Cloud API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/threads", response_model=list[ThreadSummary])
async def get_threads(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[ThreadSummary]:
    rows = await run_in_threadpool(list_user_threads, current_user.id)
    return [ThreadSummary(**row) for row in rows]


@app.get("/threads/{thread_id}/history", response_model=ThreadHistoryResponse)
async def get_thread_history(
    thread_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ThreadHistoryResponse:
    owner = await run_in_threadpool(get_thread_owner, thread_id)
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )
    if owner != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para ver esta conversación.",
        )

    messages = await run_in_threadpool(get_thread_messages, thread_id)
    return ThreadHistoryResponse(
        thread_id=thread_id,
        messages=[MessageItem(**msg) for msg in messages],
    )


@app.post("/chat", response_model=ChatResponse)
async def post_chat(
    payload: ChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ChatResponse:
    clean_message = payload.message.strip()
    if not clean_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El mensaje no puede estar vacío.",
        )

    thread_id = (payload.thread_id or "").strip() or str(uuid.uuid4())

    try:
        await run_in_threadpool(
            ensure_user_thread,
            thread_id,
            current_user.id,
            clean_message,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    result = await run_in_threadpool(invoke_moodify_agent, thread_id, clean_message)
    return ChatResponse(
        thread_id=thread_id,
        reply=result["reply"],
        sources=result["sources"],
    )


@app.post("/knowledge/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge(
    file: UploadFile | None = File(default=None),
    source: str | None = Form(default=None),
    text: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> KnowledgeUploadResponse:
    if file is not None and file.filename:
        content = await file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo enviado está vacío.",
            )
        resolved_source = (source or file.filename).strip()
        try:
            chunks = await run_in_threadpool(
                ingest_file_bytes,
                file.filename,
                content,
                resolved_source,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        return KnowledgeUploadResponse(
            source=resolved_source,
            chunks_indexed=chunks,
            message=f"Documento '{resolved_source}' indexado por {current_user.email or current_user.id}.",
        )

    if text is not None and text.strip():
        resolved_source = (source or "nota-usuario.md").strip()
        try:
            chunks = await run_in_threadpool(
                ingest_text,
                text,
                resolved_source,
                {"uploaded_by": current_user.id},
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        return KnowledgeUploadResponse(
            source=resolved_source,
            chunks_indexed=chunks,
            message=f"Texto '{resolved_source}' indexado correctamente.",
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Debes adjuntar un archivo (.txt, .md, .pdf) o enviar texto para indexar.",
    )
