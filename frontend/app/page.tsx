"use client";

import { useState, useEffect } from "react";
import UrlForm from "@/components/UrlForm";
import ResultCard from "@/components/ResultCard";
import ProfileHeader from "@/components/ProfileHeader";
import ReasonList from "@/components/ReasonList";
import { analyzeUrl } from "@/lib/api";
import { AnalysisResponse } from "@/lib/types";

export default function Home() {
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDarkMode, setIsDarkMode] = useState(false);

  // Initialize theme from system preference or local storage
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

  const handleUrlSubmit = async (url: string) => {
    setIsLoading(true);
    setError(null);
    setResult(null);

    try {
      const data = await analyzeUrl(url);
      setResult(data);
    } catch (err: any) {
      setError(err.message || "Failed to analyze profile. Please check the handle and try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex-grow flex flex-col justify-between">
      {/* Header Bar */}
      <header className="border-b border-[var(--card-border)] bg-[var(--card-bg)]/80 backdrop-blur-md sticky top-0 z-50 transition-colors duration-300">
        <div className="max-w-6xl mx-auto px-4 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <span className="text-xl font-bold tracking-tight text-[var(--foreground)]">VerifID</span>
            <span className="text-[10px] uppercase font-bold text-white bg-[var(--accent)] px-2 py-0.5 rounded">Web</span>
          </div>

          <button
            onClick={toggleTheme}
            className="p-2 rounded-full border border-[var(--card-border)] hover:bg-[var(--background)] transition-colors"
            title="Toggle theme"
            aria-label="Toggle theme"
          >
            {isDarkMode ? (
              // Sun icon for light mode
              <svg className="w-5 h-5 text-yellow-500" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="5" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
              </svg>
            ) : (
              // Moon icon for dark mode
              <svg className="w-5 h-5 text-indigo-600" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
              </svg>
            )}
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-4xl mx-auto px-4 py-12 md:py-16 w-full space-y-10 flex-grow flex flex-col justify-center">
        {/* Intro */}
        <div className="text-center space-y-4 max-w-2xl mx-auto">
          <h1 className="apple-header text-[var(--foreground)] tracking-tight">
            X Profile Verification
          </h1>
          <p className="apple-subhead max-w-xl mx-auto">
            Audit any profile handle instantly. Our ML model evaluates metadata and tweeting style to isolate bot networks.
          </p>
        </div>

        {/* Input Form */}
        <div className="w-full">
          <UrlForm onSubmit={handleUrlSubmit} isLoading={isLoading} />
        </div>

        {/* Error message */}
        {error && (
          <div className="apple-card p-5 border-red-200/50 dark:border-red-900/30 bg-red-500/5 text-center max-w-2xl mx-auto animate-fade-in">
            <p className="text-sm font-medium text-red-500 dark:text-red-400">
              {error}
            </p>
          </div>
        )}

        {/* Loading placeholder */}
        {isLoading && (
          <div className="flex flex-col items-center justify-center py-10 space-y-3 animate-pulse">
            <div className="w-12 h-12 border-4 border-[var(--accent)] border-t-transparent rounded-full animate-spin" />
            <p className="text-sm text-[var(--secondary-foreground)]">Computing features & model probability...</p>
          </div>
        )}

        {/* Results output */}
        {result && (
          <div className="space-y-8 w-full">
            <ResultCard result={result} />
            <ProfileHeader profile={result.profile} platform={result.platform} />
            <ReasonList reasons={result.reasons} />
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--card-border)] bg-[var(--card-bg)] py-6 text-center text-xs text-[var(--secondary-foreground)] transition-colors duration-300">
        <div className="max-w-6xl mx-auto px-4">
          <p>© {new Date().getFullYear()} VerifID. Machine learning models may output classification uncertainties; verify suspicious users independently.</p>
        </div>
      </footer>
    </div>
  );
}
