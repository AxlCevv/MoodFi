import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Moodify — Curador Musical Emocional",
  description:
    "Curador musical inteligente basado en estados de ánimo con LangChain, PGVector y Spotify.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-obsidian text-zinc-100 antialiased">
        {children}
      </body>
    </html>
  );
}
