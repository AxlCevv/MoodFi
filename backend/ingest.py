import argparse
import json
from pathlib import Path

from langchain_core.documents import Document

from rag import ingest_documents, ingest_file_bytes


INITIAL_KNOWLEDGE: list[dict[str, str]] = [
    {
        "source": "guia-valencia-energia.md",
        "content": (
            "Modelo de Valencia y Energía en Moodify:\n"
            "La curaduría emocional de Moodify clasifica la música en dos ejes principales: "
            "valencia emocional (qué tan positiva, luminosa o melancólica se percibe una canción) "
            "y energía percibida (intensidad rítmica, dinámica y nivel de activación). "
            "Combinar ambos ejes evita recomendaciones genéricas: un ánimo triste con energía baja "
            "requiere texturas íntimas, mientras que una frustración de energía alta responde mejor "
            "a ritmos intensos de catarsis."
        ),
    },
    {
        "source": "perfil-animo-alegria-euforia.md",
        "content": (
            "Perfil Emocional: Alegría, Euforia y Celebración\n"
            "Valencia: alta (luminosa, optimista). Energía: media-alta a alta. "
            "Tempo orientativo: 110 a 132 BPM.\n"
            "Géneros recomendados: Nu-disco, pop bailable, funk contemporáneo, house melódico, "
            "reguetón festivo y synth-pop brillante.\n"
            "Criterio de curaduría: prioriza líneas de bajo dinámicas, estribillos abiertos, "
            "percusión nítida y progresiones armónicas mayores que mantengan el impulso positivo "
            "sin saturar en los primeros minutos."
        ),
    },
    {
        "source": "perfil-animo-calma-enfoque.md",
        "content": (
            "Perfil Emocional: Calma, Concentración y Estudio Profundo\n"
            "Valencia: neutra a ligeramente cálida. Energía: baja a media-baja. "
            "Tempo orientativo: 65 a 95 BPM.\n"
            "Géneros recomendados: Lo-fi hip-hop instrumental, ambient cálido, neoclásica minimalista, "
            "jazz suave, downtempo electrónico y bossa nova instrumental.\n"
            "Criterio de curaduría: evita cambios bruscos de volumen, letras densas en el idioma del lector "
            "y percusiones agresivas; busca continuidad textural para sostener la atención."
        ),
    },
    {
        "source": "perfil-animo-melancolia-catarsis.md",
        "content": (
            "Perfil Emocional: Melancolía, Tristeza y Reflexión\n"
            "Valencia: baja. Energía: baja a media.\n"
            "Géneros recomendados: Indie folk acústico, R&B alternativo, soul lento, dream pop, "
            "balada contemporánea y piano intimista.\n"
            "Criterio de curaduría: aplica el principio de iso-principio musical: comienza acompañando "
            "el estado emocional actual con arreglos cálidos y honestos antes de ofrecer una transición "
            "gradual hacia temas de alivio o esperanza si el usuario lo desea."
        ),
    },
    {
        "source": "perfil-animo-energia-entrenamiento.md",
        "content": (
            "Perfil Emocional: Motivación, Entrenamiento y Alta Activación\n"
            "Valencia: media-alta o intensa. Energía: alta. Tempo orientativo: 122 a 150 BPM.\n"
            "Géneros recomendados: Hip-hop enérgico, trap latino, reguetón de alto pulso, "
            "drum and bass, techno melódico y rock alternativo rítmico.\n"
            "Criterio de curaduría: estructura la playlist en tres fases: calentamiento progresivo, "
            "bloque pico de cadencia constante y enfriamiento final con menor densidad rítmica."
        ),
    },
    {
        "source": "perfil-animo-nostalgia-nocturno.md",
        "content": (
            "Perfil Emocional: Nostalgia, Conducción Nocturna y Desconexión\n"
            "Valencia: mixta (agridulce, evocadora). Energía: media-baja a media.\n"
            "Géneros recomendados: Synthwave, city pop, indie rock atmosférico, trip-hop, "
            "bolero moderno y R&B nocturno.\n"
            "Criterio de curaduría: favorece sintetizadores envolventes, reverberación espacial, "
            "tempos medios entre 85 y 112 BPM y transiciones fluidas entre pistas."
        ),
    },
    {
        "source": "perfil-animo-ansiedad-regulacion.md",
        "content": (
            "Perfil Emocional: Ansiedad, Sobrecarga Mental y Regulación Emocional\n"
            "Valencia: neutra y segura. Energía: baja y estable. Tempo orientativo: 60 a 80 BPM.\n"
            "Géneros recomendados: Ambient orgánico, guitarra acústica suave, piano neoclásico, "
            "paisajes sonoros naturales y dub tranquilo.\n"
            "Criterio de curaduría: evita frecuencias agudas estridentes, síncopas impredecibles "
            "y crescendos repentinos; la previsibilidad rítmica ayuda a desacelerar el ritmo interno."
        ),
    },
    {
        "source": "reglas-curaduria-moodify.md",
        "content": (
            "Reglas de Curaduría y Límites de Moodify:\n"
            "1. Adapta cada playlist al estado de ánimo, actividad y preferencias explícitas del usuario "
            "sin imponer estereotipos de género musical.\n"
            "2. Mantén coherencia de transición entre canciones para evitar saltos abruptos de energía.\n"
            "3. Cita siempre las fuentes de conocimiento consultadas y verifica cada canción en Spotify "
            "antes de proponer títulos o crear playlists privadas.\n"
            "4. Limita las conversaciones estrictamente a música, emociones, curaduría sonora y Spotify."
        ),
    },
]


MUSIC_KNOWLEDGE_FILE = Path(__file__).parent / "knowledge_data" / "music.json"


def load_music_taxonomy_documents() -> list[Document]:
    """Convert Moodify's project music taxonomy into cited RAG documents."""
    if not MUSIC_KNOWLEDGE_FILE.exists():
        return []

    payload = json.loads(MUSIC_KNOWLEDGE_FILE.read_text(encoding="utf-8"))
    documents: list[Document] = []
    for item in payload.get("documents", []):
        fields = [
            ("Género", item.get("genre")),
            ("Subgéneros", item.get("subgenres")),
            ("Estados de ánimo", item.get("moods")),
            ("Actividades", item.get("activities")),
            ("Energía orientativa", item.get("energy")),
            ("Descripción", item.get("description")),
            ("Artistas de ejemplo", item.get("artists_examples")),
        ]
        lines = ["Taxonomía musical de Moodify"]
        for label, value in fields:
            if isinstance(value, list):
                rendered = ", ".join(str(entry) for entry in value)
            else:
                rendered = str(value or "").strip()
            if rendered:
                lines.append(f"{label}: {rendered}")

        source_id = str(item.get("id") or "documento")
        documents.append(
            Document(
                page_content="\n".join(lines),
                metadata={
                    "source": f"knowledge_data/music.json#{source_id}",
                    "kind": "music_taxonomy",
                    "version": payload.get("version", 1),
                },
            )
        )
    return documents


def ingest_initial_knowledge() -> int:
    docs = [
        Document(page_content=item["content"], metadata={"source": item["source"]})
        for item in INITIAL_KNOWLEDGE
    ]
    docs.extend(load_music_taxonomy_documents())
    return ingest_documents(docs)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Indexa la base de conocimiento musical de Moodify en Supabase PGVector."
    )
    parser.add_argument(
        "--file",
        type=str,
        default="",
        help="Ruta opcional de un archivo .txt, .md o .pdf adicional para indexar.",
    )
    args = parser.parse_args()

    if args.file:
        path = Path(args.file)
        if not path.exists():
            raise FileNotFoundError(f"No existe el archivo: {path}")
        chunks = ingest_file_bytes(filename=path.name, content=path.read_bytes(), source=path.name)
        print(f"Archivo '{path.name}' indexado correctamente: {chunks} fragmentos.")
        return

    chunks = ingest_initial_knowledge()
    print(f"Base de conocimiento inicial de Moodify indexada correctamente: {chunks} fragmentos.")


if __name__ == "__main__":
    main()
