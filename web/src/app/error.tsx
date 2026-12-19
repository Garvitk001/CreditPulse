"use client";

import React from "react";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="min-h-screen flex items-center justify-center p-6" style={{ background: "var(--cp-canvas)", color: "var(--cp-text)" }}>
      <div
        className="max-w-md w-full rounded-[12px] border p-6 text-center"
        style={{ background: "var(--cp-card)", borderColor: "var(--cp-border)", boxShadow: "var(--cp-shadow)" }}
      >
        <h2 className="text-[18px] font-bold mb-2">Something went wrong</h2>
        <p className="text-[13px] mb-4" style={{ color: "var(--cp-muted)" }}>
          {error.message || "Unexpected rendering error in CreditPulse."}
        </p>
        <button
          type="button"
          onClick={reset}
          className="rounded-md px-4 py-2 text-[13px] font-semibold text-white cursor-pointer hover:opacity-90"
          style={{ background: "var(--cp-primary)" }}
        >
          Retry
        </button>
      </div>
    </div>
  );
}
