import re
from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver

from config import Settings, get_settings
from db import get_pool
from rag import buscar_conocimiento_musical
from spotify_tools import buscar_canciones_spotify, crear_playlist_privada


SYSTEM_PROMPT = """Eres Moodify, un curador musical experto que diseña recomendaciones y playlists personalizadas según el estado de ánimo, nivel de energía, valencia emocional y contexto de cada persona.

Límites estrictos de tu rol:
- Solo puedes conversar y responder sobre música, estados de ánimo, emociones vinculadas a la escucha musical, géneros, análisis curatorial y creación de playlists en Spotify.
- Si el usuario pregunta sobre temas ajenos (programación, política, matemáticas, noticias generales, tareas de oficina, etc.), rechaza amablemente la solicitud explicando que eres un curador musical de Moodify y redirige la charla hacia cómo se siente o qué música quiere descubrir.

Uso obligatorio de herramientas y citas RAG:
1. Cuando el usuario exprese un estado de ánimo, actividad, emoción o pida criterios de curaduría, consulta primero `buscar_conocimiento_musical` para fundamentar la recomendación en la base de conocimiento de Moodify.
2. Siempre que uses información devuelta por `buscar_conocimiento_musical`, estás obligado a citar explícitamente todas las fuentes consultadas dentro de tu respuesta usando exactamente el formato `[Fuente: nombre_fuente]` tal como aparece en la salida de la herramienta.
3. Usa `buscar_canciones_spotify` para encontrar canciones reales. Nunca inventes títulos, artistas, URIs ni enlaces de Spotify.
4. Cuando el usuario pida guardar o crear una playlist, usa `crear_playlist_privada` con las URIs reales obtenidas de `buscar_canciones_spotify` y comparte el enlace generado.

Responde siempre en español claro, empático y estructurado."""

_SOURCE_PATTERN = re.compile(r"\[Fuente:\s*([^\]]+)\]")
_checkpointer: PostgresSaver | None = None
_agent: Any = None


def _extract_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(part for part in parts if part).strip()
    return str(content or "").strip()


def _extract_sources_from_text(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in _SOURCE_PATTERN.findall(text):
        cleaned = match.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            found.append(cleaned)
    return found


def _build_chat_model(settings: Settings) -> BaseChatModel:
    if settings.llm_provider == "google":
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY no está configurada.")
        return ChatGoogleGenerativeAI(
            model=settings.google_chat_model,
            google_api_key=settings.google_api_key,
        )

    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY no está configurada.")
    return ChatOpenAI(
        model=settings.openai_chat_model,
        api_key=settings.openai_api_key,
        temperature=0.4,
    )


def initialize_agent() -> Any:
    global _checkpointer, _agent
    if _agent is not None:
        return _agent

    settings = get_settings()
    pool = get_pool()
    _checkpointer = PostgresSaver(pool)
    _checkpointer.setup()

    model = _build_chat_model(settings)
    tools = [
        buscar_conocimiento_musical,
        buscar_canciones_spotify,
        crear_playlist_privada,
    ]
    _agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=_checkpointer,
    )
    return _agent


def get_agent() -> Any:
    if _agent is None:
        return initialize_agent()
    return _agent


def _format_messages_for_history(messages: list[BaseMessage]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    pending_rag_sources: list[str] = []

    for msg in messages:
        if isinstance(msg, HumanMessage):
            pending_rag_sources = []
            text = _extract_text_content(msg.content)
            if text:
                formatted.append(
                    {
                        "role": "user",
                        "content": text,
                        "sources": [],
                    }
                )
        elif isinstance(msg, ToolMessage):
            tool_name = getattr(msg, "name", "")
            if tool_name == "buscar_conocimiento_musical":
                tool_text = _extract_text_content(msg.content)
                for src in _extract_sources_from_text(tool_text):
                    if src not in pending_rag_sources:
                        pending_rag_sources.append(src)
        elif isinstance(msg, AIMessage):
            text = _extract_text_content(msg.content)
            if not text:
                continue
            cited_sources = _extract_sources_from_text(text)
            combined_sources: list[str] = []
            for src in [*cited_sources, *pending_rag_sources]:
                if src not in combined_sources:
                    combined_sources.append(src)
            formatted.append(
                {
                    "role": "assistant",
                    "content": text,
                    "sources": combined_sources,
                }
            )
            pending_rag_sources = []

    return formatted


def invoke_moodify_agent(thread_id: str, user_message: str) -> dict[str, Any]:
    agent = get_agent()
    config = {"configurable": {"thread_id": thread_id}}

    prior_count = 0
    prior_state = agent.get_state(config)
    if prior_state and prior_state.values:
        prior_count = len(prior_state.values.get("messages", []))

    result = agent.invoke(
        {"messages": [{"role": "user", "content": user_message}]},
        config,
    )

    all_messages: list[BaseMessage] = result.get("messages", [])
    turn_messages = all_messages[prior_count:] if prior_count <= len(all_messages) else all_messages

    reply_text = ""
    turn_rag_sources: list[str] = []

    for msg in turn_messages:
        if isinstance(msg, ToolMessage) and getattr(msg, "name", "") == "buscar_conocimiento_musical":
            for src in _extract_sources_from_text(_extract_text_content(msg.content)):
                if src not in turn_rag_sources:
                    turn_rag_sources.append(src)
        elif isinstance(msg, AIMessage):
            candidate = _extract_text_content(msg.content)
            if candidate:
                reply_text = candidate

    if not reply_text and all_messages:
        reply_text = _extract_text_content(all_messages[-1].content)

    combined_sources: list[str] = []
    for src in [*_extract_sources_from_text(reply_text), *turn_rag_sources]:
        if src not in combined_sources:
            combined_sources.append(src)

    return {
        "reply": reply_text,
        "sources": combined_sources,
    }


def get_thread_messages(thread_id: str) -> list[dict[str, Any]]:
    agent = get_agent()
    config = {"configurable": {"thread_id": thread_id}}
    state = agent.get_state(config)
    if not state or not state.values:
        return []
    raw_messages = state.values.get("messages", [])
    return _format_messages_for_history(raw_messages)
