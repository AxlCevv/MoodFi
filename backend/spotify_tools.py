import re

from langchain_core.tools import tool
import spotipy
from spotipy.cache_handler import MemoryCacheHandler
from spotipy.oauth2 import SpotifyClientCredentials, SpotifyOAuth

from config import get_settings


_TRACK_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{22}$")


def _build_search_client() -> spotipy.Spotify:
    settings = get_settings()
    if not settings.spotipy_client_id or not settings.spotipy_client_secret:
        raise RuntimeError(
            "SPOTIPY_CLIENT_ID y SPOTIPY_CLIENT_SECRET deben estar configurados."
        )
    auth_manager = SpotifyClientCredentials(
        client_id=settings.spotipy_client_id,
        client_secret=settings.spotipy_client_secret,
    )
    return spotipy.Spotify(auth_manager=auth_manager)


def _build_user_client() -> spotipy.Spotify:
    settings = get_settings()
    if not settings.spotipy_client_id or not settings.spotipy_client_secret:
        raise RuntimeError(
            "SPOTIPY_CLIENT_ID y SPOTIPY_CLIENT_SECRET deben estar configurados."
        )
    if not settings.spotify_refresh_token:
        raise RuntimeError(
            "SPOTIFY_REFRESH_TOKEN es obligatorio para crear playlists privadas en la nube."
        )

    cache_handler = MemoryCacheHandler()
    auth_manager = SpotifyOAuth(
        client_id=settings.spotipy_client_id,
        client_secret=settings.spotipy_client_secret,
        redirect_uri=settings.spotipy_redirect_uri,
        scope="playlist-modify-private",
        cache_handler=cache_handler,
        open_browser=False,
    )
    token_info = auth_manager.refresh_access_token(settings.spotify_refresh_token)
    access_token = token_info.get("access_token")
    if not access_token:
        raise RuntimeError("No se pudo obtener un access_token válido desde Spotify.")
    return spotipy.Spotify(auth=access_token)


def _normalize_track_uri(raw_uri: str) -> str | None:
    cleaned = raw_uri.strip()
    if cleaned.startswith("spotify:track:"):
        track_id = cleaned.split("spotify:track:", 1)[1].strip()
        if _TRACK_ID_PATTERN.match(track_id):
            return f"spotify:track:{track_id}"
        return None
    if "open.spotify.com/track/" in cleaned:
        track_part = cleaned.split("open.spotify.com/track/", 1)[1]
        track_id = track_part.split("?", 1)[0].strip("/")
        if _TRACK_ID_PATTERN.match(track_id):
            return f"spotify:track:{track_id}"
        return None
    if _TRACK_ID_PATTERN.match(cleaned):
        return f"spotify:track:{cleaned}"
    return None


@tool
def buscar_canciones_spotify(consulta: str, limite: int = 8) -> str:
    """Busca canciones reales en Spotify y devuelve título, artistas, URI y enlace."""
    safe_limit = max(1, min(int(limite), 20))
    clean_query = consulta.strip()
    if not clean_query:
        return "La consulta de búsqueda en Spotify no puede estar vacía."

    try:
        sp = _build_search_client()
        response = sp.search(q=clean_query, type="track", limit=safe_limit)
    except Exception as exc:
        return f"Error al buscar canciones en Spotify: {exc}"

    items = response.get("tracks", {}).get("items", [])
    if not items:
        return f"No se encontraron canciones en Spotify para la consulta: '{clean_query}'."

    lines: list[str] = []
    for idx, track in enumerate(items, start=1):
        title = track.get("name", "Sin título")
        artists = ", ".join(
            artist.get("name", "Desconocido") for artist in track.get("artists", [])
        )
        uri = track.get("uri", "")
        url = track.get("external_urls", {}).get("spotify", "")
        lines.append(
            f"{idx}. {title} — {artists}\n"
            f"   URI: {uri}\n"
            f"   Enlace: {url}"
        )

    return "\n".join(lines)


@tool
def crear_playlist_privada(
    nombre: str,
    descripcion: str,
    uris_canciones: list[str],
) -> str:
    """Crea una playlist privada (public=False) en Spotify y agrega las URIs de canciones seleccionadas."""
    clean_name = nombre.strip()
    if not clean_name:
        return "El nombre de la playlist no puede estar vacío."

    valid_uris: list[str] = []
    seen: set[str] = set()
    for raw_uri in uris_canciones:
        normalized = _normalize_track_uri(raw_uri)
        if normalized and normalized not in seen:
            seen.add(normalized)
            valid_uris.append(normalized)

    if not valid_uris:
        return "No se proporcionaron URIs válidas de canciones de Spotify (formato spotify:track:...)."

    try:
        sp = _build_user_client()
        profile = sp.current_user()
        spotify_user_id = profile["id"]
        playlist = sp.user_playlist_create(
            user=spotify_user_id,
            name=clean_name,
            public=False,
            description=descripcion.strip(),
        )
        playlist_id = playlist["id"]
        for start in range(0, len(valid_uris), 100):
            sp.playlist_add_items(
                playlist_id=playlist_id,
                items=valid_uris[start:start + 100],
            )
    except Exception as exc:
        return f"Error al crear la playlist privada en Spotify: {exc}"

    playlist_url = playlist.get("external_urls", {}).get("spotify", "")
    return (
        f"Playlist privada creada con éxito.\n"
        f"Nombre: {playlist.get('name', clean_name)}\n"
        f"ID: {playlist_id}\n"
        f"Canciones agregadas: {len(valid_uris)}\n"
        f"Enlace: {playlist_url}"
    )
