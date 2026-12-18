export interface ThreadSummary {
  thread_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources: string[];
}

export interface ChatResponse {
  thread_id: string;
  reply: string;
  sources: string[];
}

export interface ThreadHistoryResponse {
  thread_id: string;
  messages: ChatMessage[];
}

export interface KnowledgeUploadResponse {
  source: string;
  chunks_indexed: number;
  message: string;
}

function getApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
}

async function parseError(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (data?.detail) {
      return data.detail;
    }
  } catch {
    // Fallback to HTTP status text when response body is not JSON
  }
  return `Error ${response.status}: ${response.statusText || "Solicitud fallida"}`;
}

export async function fetchThreads(token: string): Promise<ThreadSummary[]> {
  const response = await fetch(`${getApiBaseUrl()}/threads`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as ThreadSummary[];
}

export async function fetchThreadHistory(
  token: string,
  threadId: string
): Promise<ThreadHistoryResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/threads/${encodeURIComponent(threadId)}/history`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as ThreadHistoryResponse;
}

export async function sendChatMessage(
  token: string,
  message: string,
  threadId: string | null
): Promise<ChatResponse> {
  const response = await fetch(`${getApiBaseUrl()}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      message,
      thread_id: threadId,
    }),
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as ChatResponse;
}

export async function uploadKnowledgeDocument(
  token: string,
  payload: { file?: File | null; source?: string; text?: string }
): Promise<KnowledgeUploadResponse> {
  const formData = new FormData();
  if (payload.file) {
    formData.append("file", payload.file);
  }
  if (payload.source?.trim()) {
    formData.append("source", payload.source.trim());
  }
  if (payload.text?.trim()) {
    formData.append("text", payload.text.trim());
  }

  const response = await fetch(`${getApiBaseUrl()}/knowledge/upload`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as KnowledgeUploadResponse;
}
