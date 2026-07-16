"use client";

import { useState } from "react";

interface UrlFormProps {
  onSubmit: (url: string) => void;
  isLoading: boolean;
}

export default function UrlForm({ onSubmit, isLoading }: UrlFormProps) {
  const [inputValue, setInputValue] = useState("");
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const val = inputValue.trim();
    if (!val) {
      setError("Please enter an X profile URL or handle.");
      return;
    }

    onSubmit(val);
  };

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl mx-auto space-y-3">
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-grow">
          <input
            type="text"
            className="apple-input w-full px-5 py-4 text-base shadow-sm focus:outline-none"
            placeholder="Enter X profile link (e.g., https://x.com/jack) or handle"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            disabled={isLoading}
          />
        </div>
        <button
          type="submit"
          className="apple-btn-primary px-8 py-4 bg-[#0071e3] hover:bg-[#147ce5] text-white flex items-center justify-center min-w-[140px] disabled:opacity-50"
          disabled={isLoading}
        >
          {isLoading ? (
            <svg className="animate-spin h-5 w-5 text-white" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
            </svg>
          ) : (
            "Analyze"
          )}
        </button>
      </div>
      {error && (
        <p className="text-red-500 dark:text-red-400 text-sm px-2 animate-fade-in">
          {error}
        </p>
      )}
    </form>
  );
}
