"use client";

import React, { useState } from "react";
import { BookPlus, FileText, Loader2, Upload, X } from "lucide-react";
import { uploadKnowledgeDocument } from "@/lib/api";

interface KnowledgeModalProps {
  isOpen: boolean;
  token: string | null;
  onClose: () => void;
}

export function KnowledgeModal({ isOpen, token, onClose }: KnowledgeModalProps) {
  const [mode, setMode] = useState<"file" | "text">("file");
  const [file, setFile] = useState<File | null>(null);
  const [sourceName, setSourceName] = useState("");
  const [rawText, setRawText] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  if (!isOpen) {
    return null;
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!token) {
      setError("Sesión no válida. Inicia sesión nuevamente.");
      return;
    }

    setError(null);
    setSuccess(null);

    if (mode === "file" && !file) {
      setError("Selecciona un archivo .txt, .md o .pdf para indexar.");
      return;
    }
    if (mode === "text" && !rawText.trim()) {
      setError("Escribe el contenido musical o emocional que deseas indexar.");
      return;
    }

    setIsSubmitting(true);
    try {
      const response = await uploadKnowledgeDocument(token, {
        file: mode === "file" ? file : null,
        source: sourceName,
        text: mode === "text" ? rawText : undefined,
      });
      setSuccess(
        `Indexado "${response.source}" (${response.chunks_indexed} fragmentos en PGVector).`
      );
      setFile(null);
      setRawText("");
      setSourceName("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo subir el documento.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-2xl border border-white/10 bg-panel p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400">
              <BookPlus className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">
                Base de conocimiento RAG
              </h2>
              <p className="text-xs text-zinc-400">
                Indexa perfiles emocionales, géneros o guías en Supabase PGVector
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/10 hover:text-white"
            aria-label="Cerrar modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mb-4 grid grid-cols-2 gap-2 rounded-xl bg-obsidian p-1">
          <button
            type="button"
            onClick={() => {
              setMode("file");
              setError(null);
              setSuccess(null);
            }}
            className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-medium transition ${
              mode === "file"
                ? "bg-elevated text-white shadow"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <Upload className="h-3.5 w-3.5" />
            Subir archivo
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("text");
              setError(null);
              setSuccess(null);
            }}
            className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-medium transition ${
              mode === "text"
                ? "bg-elevated text-white shadow"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            Pegar texto
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300">
              Nombre de la fuente (metadata[&quot;source&quot;])
            </label>
            <input
              type="text"
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="ej. guia-jazz-nocturno.md"
              className="w-full rounded-xl border border-white/10 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          {mode === "file" ? (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Archivo (.txt, .md o .pdf)
              </label>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/20 bg-obsidian/70 px-4 py-6 text-center transition hover:border-emerald-500/60">
                <Upload className="mb-2 h-6 w-6 text-emerald-400" />
                <span className="text-sm text-zinc-200">
                  {file ? file.name : "Haz clic para seleccionar un documento"}
                </span>
                <span className="mt-1 text-xs text-zinc-500">
                  Se dividirá en fragmentos de 500 caracteres (solapamiento 80)
                </span>
                <input
                  type="file"
                  accept=".txt,.md,.markdown,.pdf"
                  className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>
          ) : (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Contenido del documento
              </label>
              <textarea
                rows={5}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                placeholder="Describe perfiles de ánimo, valencia, energía, tempo y géneros musicales..."
                className="w-full rounded-xl border border-white/10 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
              {error}
            </div>
          )}

          {success && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-300">
              {success}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-zinc-300 transition hover:bg-white/5"
            >
              Cerrar
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSubmitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {isSubmitting ? "Indexando..." : "Indexar documento"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
