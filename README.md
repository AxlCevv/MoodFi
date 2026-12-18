# Moodify (LangChain + Supabase + Render + Vercel)

Aplicación full-stack de curaduría musical emocional lista para desplegar en la nube. Utiliza **LangChain (`create_agent`)**, **LangGraph (`PostgresSaver`)**, **PGVector** sobre PostgreSQL en **Supabase**, **Supabase Auth**, herramientas reales de **Spotify** con `spotipy` y una interfaz propia en **Next.js (App Router + Tailwind CSS)**.

---

## Estructura del proyecto

```text
moodify-langchain-cloud/
├── backend/
│   ├── agent.py              # Agente LangChain (create_agent) + PostgresSaver
│   ├── auth.py               # Validación Bearer JWT contra Supabase Auth
│   ├── config.py             # Carga de variables de entorno y normalización de DATABASE_URL
│   ├── db.py                 # Pool psycopg3 y asociación thread_id <-> user_id
│   ├── ingest.py             # Ingesta inicial de conocimiento Moodify y CLI para archivos
│   ├── knowledge_data/
│   │   └── music.json        # Taxonomía musical propia de Moodify
│   ├── main.py               # API FastAPI (/threads, /threads/{id}/history, /chat, /knowledge/upload)
│   ├── rag.py                # PGVector + Gemini/OpenAI Embeddings + herramienta RAG
│   ├── requirements.txt
│   ├── schema.sql            # Extensión pgvector y tabla moodify_threads
│   ├── spotify_tools.py      # @tool buscar_canciones_spotify y crear_playlist_privada
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── globals.css
│   │   │   ├── layout.tsx
│   │   │   ├── login/page.tsx # Registro e inicio de sesión con @supabase/supabase-js
│   │   │   └── page.tsx       # Interfaz de chat, historial por usuario, citas RAG y subida de docs
│   │   ├── components/
│   │   │   ├── KnowledgeModal.tsx
│   │   │   └── MessageContent.tsx
│   │   └── lib/
│   │       ├── api.ts
│   │       └── supabase.ts
│   ├── .env.example
│   ├── package.json
│   ├── tailwind.config.ts
│   └── tsconfig.json
└── README.md
```

## Base de conocimiento RAG

La ingesta inicial combina las guías de curaduría de Moodify con la taxonomía propia de `backend/knowledge_data/music.json` (géneros, estados de ánimo, actividades y artistas de ejemplo). Cada entrada conserva una fuente con su identificador para poder citarla en las respuestas. Los documentos se dividen con `RecursiveCharacterTextSplitter` en fragmentos de **500 caracteres** con **80 caracteres de solapamiento**: el tamaño mantiene cada criterio musical enfocado, y el solapamiento conserva contexto cuando un pasaje largo cruza el límite entre fragmentos. Los embeddings y fragmentos se guardan en la colección persistente PGVector configurada en Supabase. Se aceptan documentos adicionales `.txt`, `.md` y `.pdf` mediante la interfaz o `python ingest.py --file ruta/documento.pdf`.

---

## 1. Configuración de Supabase (Auth + PostgreSQL + PGVector)

1. Crea un proyecto en [Supabase](https://supabase.com/).
2. Abre **SQL Editor** en el panel de Supabase y ejecuta:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;

   CREATE TABLE IF NOT EXISTS moodify_threads (
       thread_id TEXT PRIMARY KEY,
       user_id UUID NOT NULL,
       title TEXT NOT NULL DEFAULT 'Nueva conversación',
       created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
       updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
   );

   CREATE INDEX IF NOT EXISTS idx_moodify_threads_user_updated
       ON moodify_threads (user_id, updated_at DESC);
   ```
   *(Este SQL también está disponible en `backend/schema.sql`. Las tablas de checkpoints de `PostgresSaver` y las tablas de `PGVector` se crean automáticamente al iniciar el backend o ejecutar `ingest.py`).*
3. En **Project Settings → API**, copia:
   - `Project URL` → `SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL`
   - `anon public` key → `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`
4. En **Connect / Database Settings**, copia la cadena de conexión PostgreSQL (`Session pooler` o `Direct connection`) como `DATABASE_URL`.
   - Si tu contraseña tiene caracteres especiales (`@`, `#`, `$`, etc.), codifícalos en URL (`%40`, `%23`, etc.).
5. En **Authentication → Providers → Email**, asegúrate de tener habilitado el proveedor **Email**.
   - *(Opcional para pruebas rápidas)*: si desactivas **Confirm email**, los usuarios nuevos entrarán automáticamente a `/` justo después de registrarse.

---

## 2. Configuración de Spotify (`spotipy`)

1. Crea una app en el [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. En **Redirect URIs**, añade `http://127.0.0.1:8888/callback` (o tu URI configurada).
3. Copia **Client ID** (`SPOTIPY_CLIENT_ID`) y **Client Secret** (`SPOTIPY_CLIENT_SECRET`).
4. Para que `crear_playlist_privada` funcione en la nube sin navegador interactivo, genera una sola vez tu `SPOTIFY_REFRESH_TOKEN` con el scope `playlist-modify-private` ejecutando localmente en `backend/`:
   ```bash
   python -c "import os; from spotipy.oauth2 import SpotifyOAuth; auth = SpotifyOAuth(client_id=os.environ['SPOTIPY_CLIENT_ID'], client_secret=os.environ['SPOTIPY_CLIENT_SECRET'], redirect_uri='http://127.0.0.1:8888/callback', scope='playlist-modify-private'); print(auth.get_access_token(as_dict=True)['refresh_token'])"
   ```
   Guarda el token impreso en `SPOTIFY_REFRESH_TOKEN`.

---

## 3. Ejecución local

### Backend (`backend/`)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # En Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

Completa `backend/.env` con tus claves reales y luego indexa la base de conocimiento inicial en Supabase `PGVector`:

```bash
python ingest.py
```

*(Para indexar documentos adicionales `.txt`, `.md` o `.pdf` desde terminal: `python ingest.py --file ruta/documento.pdf`.)*

Inicia el servidor FastAPI:

```bash
uvicorn main:app --reload --port 8000
```

### Frontend (`frontend/`)

```bash
cd frontend
npm install
cp .env.example .env.local
```

Completa `frontend/.env.local`:

```env
NEXT_PUBLIC_SUPABASE_URL=https://tu-proyecto.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=tu-supabase-anon-key
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Ejecuta la aplicación web:

```bash
npm run dev
```

Abre `http://localhost:3000`.

---

## 4. Despliegue en Render

El archivo `render.yaml` publica el backend FastAPI como servicio web y el frontend Next.js como sitio estático. La configuración usa el plan gratuito, la región de Ohio para acercar la API a Supabase us-east-2 y referencias entre servicios para la URL pública de la API. Render entrega sitios estáticos por CDN; los servicios web gratuitos se suspenden tras 15 minutos sin tráfico.

1. Sube el contenido de este directorio a un repositorio GitHub, GitLab o Bitbucket.
2. Crea un Blueprint en Render desde ese repositorio y revisa los dos servicios propuestos.
3. Completa las variables secretas solicitadas desde los valores locales de `backend/.env` y `frontend/.env.local`. Nunca subas esos archivos al repositorio.
4. En Supabase (**Authentication → URL Configuration**), agrega el dominio público del sitio en **Site URL** y **Redirect URLs**.

La colección PGVector usa el proyecto Supabase ya configurado; el inicio del backend crea las tablas de sesiones y checkpoints. La base inicial de 14 fragmentos ya quedó indexada en Supabase.

### Variables del backend

- `LLM_PROVIDER` (`google` o `openai`)
- `GOOGLE_API_KEY` y modelos Gemini, o `OPENAI_API_KEY` y modelos OpenAI
- `DATABASE_URL`, `PGVECTOR_COLLECTION`, `SUPABASE_URL` y `SUPABASE_ANON_KEY`
- `SPOTIPY_CLIENT_ID` y `SPOTIPY_CLIENT_SECRET`
- `CORS_ORIGINS` (el Blueprint la fija al dominio del frontend)
- `SPOTIFY_REFRESH_TOKEN` solo si se activa la creación de playlists privadas

### Variables del frontend

- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- `NEXT_PUBLIC_API_URL` se conecta a la URL externa del servicio backend desde el Blueprint.

---

## 5. Despliegue manual del Backend en Render

1. Sube este repositorio a GitHub.
2. En [Render](https://render.com/), crea un nuevo **Web Service** conectado al repositorio:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
3. Configura las **Environment Variables** en Render:
   - `LLM_PROVIDER` (`google` o `openai`)
   - `GOOGLE_API_KEY` (recomendado, gratuito desde Google AI Studio)
   - `GOOGLE_CHAT_MODEL` (`gemini-3.5-flash-lite`)
   - `GOOGLE_EMBEDDING_MODEL` (`gemini-embedding-001`)
   - `OPENAI_API_KEY` (opcional si usas `LLM_PROVIDER=openai`)
   - `OPENAI_CHAT_MODEL` (`gpt-4o-mini`)
   - `OPENAI_EMBEDDING_MODEL` (`text-embedding-3-small`)
   - `DATABASE_URL`
   - `PGVECTOR_COLLECTION` (`moodify_knowledge`)
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SPOTIPY_CLIENT_ID`
   - `SPOTIPY_CLIENT_SECRET`
   - `SPOTIPY_REDIRECT_URI`
   - `SPOTIFY_REFRESH_TOKEN`
   - `CORS_ORIGINS` (ej. `https://tu-app.vercel.app`)
4. Una vez desplegado, ejecuta `python ingest.py` (desde tu entorno apuntando al mismo `DATABASE_URL` de Supabase o mediante el Shell de Render) si aún no habías indexado el conocimiento inicial.

---

## 6. Despliegue manual del Frontend en Vercel

1. En [Vercel](https://vercel.com/), importa el mismo repositorio de GitHub:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Next.js`
2. Añade las **Environment Variables**:
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `NEXT_PUBLIC_API_URL` → URL pública de tu servicio en Render (por ejemplo, `https://moodify-api.onrender.com`, sin barra final)
3. Despliega el proyecto en Vercel.
4. Copia el dominio final de Vercel (`https://tu-app.vercel.app`), actualiza `CORS_ORIGINS` en Render con ese dominio y redespliega/reinicia el backend si es necesario.
5. En Supabase (**Authentication → URL Configuration**), agrega el dominio de Vercel en **Site URL** y **Redirect URLs**.

