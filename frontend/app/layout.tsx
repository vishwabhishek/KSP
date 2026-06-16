import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "KSP Intelligence · Crime Analytics Hub",
  description: "Karnataka State Police AI-powered Crime Intelligence Platform — real 2024 data",
  keywords: "Karnataka Police, KSP, Crime Analytics, AI, FIR, Investigation, Sentinel",
};

import { AuthProvider } from "@/components/AuthWrapper";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap"
          rel="stylesheet"
        />
      </head>
      <body style={{ fontFamily: "var(--font-ui, 'Inter', sans-serif)" }}>
        <AuthProvider>
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
