"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  BookPlus,
  Disc3,
  Loader2,
  LogOut,
  Menu,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  X,
} from "lucide-react";
import { KnowledgeModal } from "@/components/KnowledgeModal";
import { MessageContent } from "@/components/MessageContent";
import {
  type ChatMessage,
  fetchThreadHistory,
  fetchThreads,
  sendChatMessage,
  type ThreadSummary,
} from "@/lib/api";
import { getSupabaseClient } from "@/lib/supabase";

const STARTER_PROMPTS = [
  "Me siento nostálgico conduciendo de noche. Recomiéndame música con criterios de Moodify y busca canciones en Spotify.",
  "Necesito energía alta para entrenar fuerte hoy; sugiere canciones reales y arma una playlist privada.",
  "Estoy un poco ansioso y necesito bajar revoluciones para estudiar enfocado.",
];

export default function ChatPage() {
  const router = useRouter();
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const [token, setToken] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState<string>("");
  const [isInitializing, setIsInitializing] = useState(true);

  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState("");

  const [isLoadingThreads, setIsLoadingThreads] = useState(false);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [isKnowledgeModalOpen, setIsKnowledgeModalOpen] = useState(false);

  const loadThreads = useCallback(async (accessToken: string) => {
    setIsLoadingThreads(true);
    try {
      const list = await fetchThreads(accessToken);
      setThreads(list);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "No se pudieron cargar tus conversaciones."
      );
    } finally {
      setIsLoadingThreads(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    const supabase = getSupabaseClient();

    async function bootstrapAuth() {
      const { data } = await supabase.auth.getSession();
      if (!mounted) {
        return;
      }
      if (!data.session) {
        router.replace("/login");
        return;
      }
      setToken(data.session.access_token);
      setUserEmail(data.session.user.email || "");
      setIsInitializing(false);
      await loadThreads(data.session.access_token);
    }

    void bootstrapAuth();

    const { data: authListener } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!mounted) {
        return;
      }
      if (!session) {
        setToken(null);
        router.replace("/login");
        return;
      }
      setToken(session.access_token);
      setUserEmail(session.user.email || "");
    });

    return () => {
      mounted = false;
      authListener.subscription.unsubscribe();
    };
  }, [loadThreads, router]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  async function handleSelectThread(threadId: string) {
    if (!token) {
      return;
    }
    setError(null);
    setActiveThreadId(threadId);
    setIsSidebarOpen(false);
    setIsLoadingHistory(true);
    try {
      const history = await fetchThreadHistory(token, threadId);
      setMessages(history.messages);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "No se pudo cargar el historial."
      );
    } finally {
      setIsLoadingHistory(false);
    }
  }

  function handleNewConversation() {
    setError(null);
    setActiveThreadId(null);
    setMessages([]);
    setIsSidebarOpen(false);
  }

  async function submitPrompt(rawMessage: string) {
    const trimmed = rawMessage.trim();
    if (!trimmed || !token || isSending) {
      return;
    }

    setError(null);
    setInputValue("");
    const optimisticUserMessage: ChatMessage = {
      role: "user",
      content: trimmed,
      sources: [],
    };
    setMessages((prev) => [...prev, optimisticUserMessage]);
    setIsSending(true);

    try {
      const response = await sendChatMessage(token, trimmed, activeThreadId);
      setActiveThreadId(response.thread_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.reply,
          sources: response.sources,
        },
      ]);
      await loadThreads(token);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error al comunicarse con Moodify."
      );
    } finally {
      setIsSending(false);
    }
  }

  async function handleFormSubmit(event: React.FormEvent) {
    event.preventDefault();
    await submitPrompt(inputValue);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitPrompt(inputValue);
    }
  }

  async function handleSignOut() {
    const supabase = getSupabaseClient();
    await supabase.auth.signOut();
    router.replace("/login");
  }

  if (isInitializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-obsidian">
        <Loader2 className="h-7 w-7 animate-spin text-emerald-400" />
      </div>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden bg-obsidian text-zinc-100">
      {isSidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 lg:hidden"
          onClick={() => setIsSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-white/10 bg-panel transition-transform duration-200 lg:static lg:translate-x-0 ${
          isSidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400">
              <Disc3 className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-white">Moodify</p>
              <p className="text-[11px] text-zinc-400">Curaduría emocional</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setIsSidebarOpen(false)}
            className="rounded-lg p-1 text-zinc-400 hover:bg-white/10 lg:hidden"
            aria-label="Cerrar menú"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-2 p-3">
          <button
            type="button"
            onClick={handleNewConversation}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-3.5 py-2.5 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
          >
            <Plus className="h-4 w-4" />
            Nueva conversación
          </button>

          <button
            type="button"
            onClick={() => setIsKnowledgeModalOpen(true)}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-elevated/70 px-3.5 py-2 text-xs font-medium text-zinc-200 transition hover:border-emerald-500/40 hover:text-white"
          >
            <BookPlus className="h-4 w-4 text-emerald-400" />
            Subir conocimiento RAG
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-2">
          <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Tus conversaciones
          </p>

          {isLoadingThreads && threads.length === 0 ? (
            <div className="flex items-center gap-2 px-2 py-3 text-xs text-zinc-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Cargando sesiones...
            </div>
          ) : threads.length === 0 ? (
            <p className="px-2 py-3 text-xs text-zinc-500">
              Aún no tienes conversaciones guardadas.
            </p>
          ) : (
            <div className="space-y-1">
              {threads.map((thread) => {
                const isActive = thread.thread_id === activeThreadId;
                return (
                  <button
                    key={thread.thread_id}
                    type="button"
                    onClick={() => void handleSelectThread(thread.thread_id)}
                    className={`flex w-full items-start gap-2.5 rounded-xl px-3 py-2.5 text-left text-xs transition ${
                      isActive
                        ? "border border-emerald-500/35 bg-emerald-500/15 text-white"
                        : "text-zinc-300 hover:bg-white/5 hover:text-white"
                    }`}
                  >
                    <MessageSquare className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span className="line-clamp-2 flex-1 leading-snug">
                      {thread.title}
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="border-t border-white/10 p-3">
          <div className="mb-2.5 truncate px-2 text-xs text-zinc-400" title={userEmail}>
            {userEmail || "Usuario autenticado"}
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 px-3 py-2 text-xs font-medium text-zinc-300 transition hover:border-red-500/35 hover:bg-red-500/10 hover:text-red-300"
          >
            <LogOut className="h-3.5 w-3.5" />
            Cerrar sesión
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex items-center justify-between border-b border-white/10 bg-panel/60 px-4 py-3 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setIsSidebarOpen(true)}
              className="rounded-lg p-1.5 text-zinc-300 hover:bg-white/10 lg:hidden"
              aria-label="Abrir menú"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-sm font-semibold text-white">
                {activeThreadId ? "Sesión musical activa" : "Nueva sesión en Moodify"}
              </h1>
              <p className="text-[11px] text-zinc-400">
                LangChain + PostgresSaver + PGVector + Spotify
              </p>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto px-4 py-6">
          <div className="mx-auto max-w-3xl space-y-5">
            {isLoadingHistory ? (
              <div className="flex flex-col items-center justify-center py-20 text-sm text-zinc-400">
                <Loader2 className="mb-2 h-6 w-6 animate-spin text-emerald-400" />
                Recuperando historial desde PostgresSaver...
              </div>
            ) : messages.length === 0 ? (
              <div className="rounded-3xl border border-white/10 bg-panel/70 p-6 sm:p-8">
                <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                  <Sparkles className="h-3.5 w-3.5" />
                  Curaduría guiada por estado de ánimo
                </div>
                <h2 className="text-xl font-bold text-white">
                  ¿Cómo te sientes hoy y qué quieres escuchar?
                </h2>
                <p className="mt-2 text-sm text-zinc-400">
                  Moodify consulta su base de conocimiento emocional en PGVector (citando
                  siempre sus fuentes), busca pistas reales en Spotify y puede crear
                  playlists privadas en tu cuenta.
                </p>

                <div className="mt-6 grid gap-2.5">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void submitPrompt(prompt)}
                      className="rounded-2xl border border-white/10 bg-obsidian/80 px-4 py-3 text-left text-xs text-zinc-200 transition hover:border-emerald-500/45 hover:bg-elevated"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, index) => (
                <div
                  key={`${msg.role}-${index}`}
                  className={`flex ${
                    msg.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3.5 sm:max-w-[82%] ${
                      msg.role === "user"
                        ? "bg-emerald-500/20 text-zinc-100 ring-1 ring-emerald-500/35"
                        : "border border-white/10 bg-panel text-zinc-200"
                    }`}
                  >
                    <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                      {msg.role === "user" ? "Tú" : "Moodify"}
                    </div>
                    <MessageContent
                      content={msg.content}
                      sources={msg.sources}
                      role={msg.role}
                    />
                  </div>
                </div>
              ))
            )}

            {isSending && (
              <div className="flex justify-start">
                <div className="flex items-center gap-2.5 rounded-2xl border border-white/10 bg-panel px-4 py-3 text-xs text-zinc-300">
                  <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />
                  Consultando base RAG y catálogo de Spotify...
                </div>
              </div>
            )}

            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-300">
                {error}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        </main>

        <footer className="border-t border-white/10 bg-panel/80 px-4 py-3.5 backdrop-blur">
          <form
            onSubmit={handleFormSubmit}
            className="mx-auto flex max-w-3xl items-end gap-2.5"
          >
            <textarea
              rows={2}
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Cuéntame tu estado de ánimo, actividad o pide una playlist privada en Spotify..."
              className="max-h-36 flex-1 resize-none rounded-2xl border border-white/10 bg-obsidian px-4 py-3 text-sm text-white placeholder-zinc-500 focus:border-emerald-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={isSending || !inputValue.trim()}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500 text-zinc-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
              aria-label="Enviar mensaje"
            >
              {isSending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </button>
          </form>
        </footer>
      </div>

      <KnowledgeModal
        isOpen={isKnowledgeModalOpen}
        token={token}
        onClose={() => setIsKnowledgeModalOpen(false)}
      />
    </div>
  );
}
