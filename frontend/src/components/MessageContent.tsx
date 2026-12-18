"use client";

import React from "react";
import { BookOpen, ExternalLink } from "lucide-react";

interface MessageContentProps {
  content: string;
  sources?: string[];
  role: "user" | "assistant";
}

const INLINE_TOKEN_REGEX = /(\[Fuente:\s*[^\]]+\]|https?:\/\/[^\s)]+|\*\*[^*]+\*\*|`[^`]+`)/g;

function renderInlineTokens(line: string): React.ReactNode[] {
  const parts = line.split(INLINE_TOKEN_REGEX);
  return parts.map((part, index) => {
    if (!part) {
      return null;
    }

    if (part.startsWith("[Fuente:") && part.endsWith("]")) {
      const sourceName = part.slice(8, -1).trim();
      return (
        <span
          key={index}
          className="mx-0.5 inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/15 px-1.5 py-0.5 text-xs font-medium text-emerald-300"
        >
          <BookOpen className="h-3 w-3 shrink-0" />
          Fuente: {sourceName}
        </span>
      );
    }

    if (part.startsWith("http://") || part.startsWith("https://")) {
      const cleanUrl = part.replace(/[.,;!?]+$/, "");
      const trailing = part.slice(cleanUrl.length);
      return (
        <React.Fragment key={index}>
          <a
            href={cleanUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-medium text-emerald-400 underline decoration-emerald-400/40 underline-offset-2 hover:text-emerald-300"
          >
            <span className="break-all">{cleanUrl}</span>
            <ExternalLink className="h-3 w-3 shrink-0" />
          </a>
          {trailing}
        </React.Fragment>
      );
    }

    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={index} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }

    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={index}
          className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-xs text-emerald-200"
        >
          {part.slice(1, -1)}
        </code>
      );
    }

    return <React.Fragment key={index}>{part}</React.Fragment>;
  });
}

export function MessageContent({ content, sources = [], role }: MessageContentProps) {
  const lines = content.split("\n");

  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {lines.map((line, index) => {
        const trimmed = line.trim();
        if (!trimmed) {
          return <div key={index} className="h-1" />;
        }

        if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
          return (
            <div key={index} className="flex gap-2 pl-1">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400/80" />
              <div className="flex-1">{renderInlineTokens(trimmed.slice(2))}</div>
            </div>
          );
        }

        return (
          <p key={index} className="whitespace-pre-wrap break-words">
            {renderInlineTokens(line)}
          </p>
        );
      })}

      {role === "assistant" && sources.length > 0 && (
        <div className="mt-3 border-t border-white/10 pt-2.5">
          <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-zinc-400">
            <BookOpen className="h-3.5 w-3.5 text-emerald-400" />
            Fuentes RAG citadas
          </div>
          <div className="flex flex-wrap gap-1.5">
            {sources.map((src) => (
              <span
                key={src}
                className="inline-flex items-center rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs text-emerald-300"
              >
                {src}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
