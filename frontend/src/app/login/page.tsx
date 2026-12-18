"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Disc3, Loader2, Lock, Mail, Sparkles } from "lucide-react";
import { getSupabaseClient } from "@/lib/supabase";

function getAuthErrorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : "";
  const normalized = message.toLowerCase();

  if (
    normalized.includes("email rate limit exceeded") ||
    normalized.includes("over_email_send_rate_limit")
  ) {
    return "Supabase limitó temporalmente el envío de correos de confirmación. No vuelvas a intentarlo ahora; espera a que se restablezca o configura un servicio SMTP propio para habilitar registros por correo.";
  }

  if (
    normalized.includes("email address not authorized") ||
    normalized.includes("email_address_not_authorized")
  ) {
    return "El correo todavía no está autorizado por el servicio SMTP de prueba de Supabase. Configura un servicio SMTP propio para permitir registros públicos.";
  }

  return message || "No se pudo completar la autenticación.";
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isCheckingSession, setIsCheckingSession] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function checkSession() {
      try {
        const supabase = getSupabaseClient();
        const { data } = await supabase.auth.getSession();
        if (active && data.session) {
          router.replace("/");
          return;
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Error de configuración.");
        }
      } finally {
        if (active) {
          setIsCheckingSession(false);
        }
      }
    }
    void checkSession();
    return () => {
      active = false;
    };
  }, [router]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setNotice(null);

    if (!email.trim() || !password) {
      setError("Ingresa tu correo y contraseña.");
      return;
    }

    setIsLoading(true);
    try {
      const supabase = getSupabaseClient();

      if (mode === "login") {
        const { data, error: signInError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (signInError) {
          throw new Error(signInError.message);
        }
        if (data.session) {
          router.replace("/");
          return;
        }
      } else {
        const { data, error: signUpError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
        });
        if (signUpError) {
          throw new Error(signUpError.message);
        }
        if (data.session) {
          router.replace("/");
          return;
        }
        setNotice(
          "Cuenta creada. Revisa tu correo para confirmar la cuenta antes de iniciar sesión."
        );
      }
    } catch (err) {
      setError(getAuthErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  if (isCheckingSession) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-obsidian">
        <Loader2 className="h-7 w-7 animate-spin text-emerald-400" />
      </div>
    );
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-obsidian px-4 py-10">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top,_rgba(16,185,129,0.16),_transparent_50%)]" />

      <div className="relative w-full max-w-md rounded-3xl border border-white/10 bg-panel/95 p-8 shadow-2xl backdrop-blur">
        <div className="mb-7 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
            <Disc3 className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Moodify</h1>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-zinc-400">
            <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            Curador musical emocional con LangChain, PGVector y Spotify
          </p>
        </div>

        <div className="mb-6 grid grid-cols-2 gap-1.5 rounded-xl bg-obsidian p-1">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
              setNotice(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold transition ${
              mode === "login"
                ? "bg-elevated text-white shadow"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Iniciar sesión
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
              setNotice(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold transition ${
              mode === "register"
                ? "bg-elevated text-white shadow"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Registrarse
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="email"
              className="mb-1.5 block text-xs font-medium text-zinc-300"
            >
              Correo electrónico
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-zinc-500" />
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="tu@correo.com"
                className="w-full rounded-xl border border-white/10 bg-obsidian py-2.5 pl-10 pr-3.5 text-sm text-white placeholder-zinc-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="password"
              className="mb-1.5 block text-xs font-medium text-zinc-300"
            >
              Contraseña
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-zinc-500" />
              <input
                id="password"
                type="password"
                required
                minLength={6}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Mínimo 6 caracteres"
                className="w-full rounded-xl border border-white/10 bg-obsidian py-2.5 pl-10 pr-3.5 text-sm text-white placeholder-zinc-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
              {error}
            </div>
          )}

          {notice && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-300">
              {notice}
            </div>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLoading && <Loader2 className="h-4 w-4 animate-spin" />}
            {mode === "login" ? "Entrar a Moodify" : "Crear cuenta"}
          </button>
        </form>
      </div>
    </main>
  );
}

