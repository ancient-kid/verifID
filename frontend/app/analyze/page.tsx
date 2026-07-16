"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import ResultCard from "@/components/ResultCard";
import ProfileHeader from "@/components/ProfileHeader";
import ReasonList from "@/components/ReasonList";
import { analyzeCapture } from "@/lib/api";
import { AnalysisResponse } from "@/lib/types";

function AnalyzeContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isDarkMode, setIsDarkMode] = useState(false);

  // Initialize theme
  useEffect(() => {
    const isDark = document.documentElement.classList.contains("dark-theme");
    setIsDarkMode(isDark);
  }, []);

  const toggleTheme = () => {
    const nextDark = !isDarkMode;
    setIsDarkMode(nextDark);
    if (nextDark) {
      document.documentElement.classList.add("dark-theme");
      document.documentElement.classList.remove("light-theme");
    } else {
      document.documentElement.classList.remove("dark-theme");
      document.documentElement.classList.add("light-theme");
    }
  };

  useEffect(() => {
    const dataParam = searchParams.get("data");
    if (!dataParam) {
      setError("No analysis payload was passed. Redirecting to home...");
      const timer = setTimeout(() => {
        router.push("/");
      }, 3000);
      return () => clearTimeout(timer);
    }

    const processPayload = async () => {
      setIsLoading(true);
      setError(null);
      try {
        // Decode URL safe Base64
        const normalizedBase64 = dataParam.replace(/-/g, "+").replace(/_/g, "/");
        const decodedJson = atob(normalizedBase64);
        const capturePayload = JSON.parse(decodedJson);

        const data = await analyzeCapture(capturePayload);
        setResult(data);
      } catch (err: any) {
        console.error(err);
        setError(err.message || "Failed to parse or analyze the extension capture payload.");
      } finally {
        setIsLoading(false);
      }
    };

    processPayload();
  }, [searchParams, router]);

  return (
    <div className="flex-grow flex flex-col justify-between">
      {/* Header Bar */}
      <header className="border-b border-[var(--card-border)] bg-[var(--card-bg)]/80 backdrop-blur-md sticky top-0 z-50 transition-colors duration-300">
        <div className="max-w-6xl mx-auto px-4 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <span className="text-xl font-bold tracking-tight text-[var(--foreground)]">VerifID</span>
            <span className="text-[10px] uppercase font-bold text-white bg-[var(--accent)] px-2 py-0.5 rounded">Analysis</span>
          </div>

          <button
            onClick={toggleTheme}
            className="p-2 rounded-full border border-[var(--card-border)] hover:bg-[var(--background)] transition-colors"
            title="Toggle theme"
            aria-label="Toggle theme"
          >
            {isDarkMode ? (
              <svg className="w-5 h-5 text-yellow-500" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="5" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
              </svg>
            ) : (
              <svg className="w-5 h-5 text-indigo-600" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
              </svg>
            )}
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-4xl mx-auto px-4 py-12 w-full space-y-8 flex-grow flex flex-col justify-center">
        {isLoading && (
          <div className="flex flex-col items-center justify-center py-16 space-y-4">
            <div className="w-12 h-12 border-4 border-[var(--accent)] border-t-transparent rounded-full animate-spin" />
            <p className="text-sm text-[var(--secondary-foreground)]">Processing extension capture & classifying profile...</p>
          </div>
        )}

        {error && (
          <div className="apple-card p-6 border-red-250 bg-red-500/5 text-center max-w-xl mx-auto space-y-4 animate-fade-in">
            <p className="text-sm font-medium text-red-500 dark:text-red-400">
              {error}
            </p>
            <button
              onClick={() => router.push("/")}
              className="text-xs text-[var(--accent)] hover:underline font-medium"
            >
              Go to Home Page
            </button>
          </div>
        )}

        {result && (
          <div className="space-y-8 w-full animate-fade-in">
            <ResultCard result={result} />
            <ProfileHeader profile={result.profile} platform={result.platform} />
            <ReasonList reasons={result.reasons} />
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--card-border)] bg-[var(--card-bg)] py-6 text-center text-xs text-[var(--secondary-foreground)] transition-colors duration-300">
        <div className="max-w-6xl mx-auto px-4">
          <p>© {new Date().getFullYear()} VerifID. Hand-off analysis uses data captured directly from the platform's API.</p>
        </div>
      </footer>
    </div>
  );
}

export default function AnalyzePage() {
  return (
    <Suspense fallback={
      <div className="min-h-screen flex items-center justify-center">
        <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
      </div>
    }>
      <AnalyzeContent />
    </Suspense>
  );
}
