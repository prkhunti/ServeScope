"use client";

import { useEffect, useState } from "react";
import { getBenchmark, getBenchmarkResults } from "@/lib/api";
import type { RunResults, RunSummary } from "@/lib/types";

const POLL_MS = 2000;

interface RunState {
  id: string;
  summary: RunSummary | null;
  results: RunResults | null;
  error: string | null;
}

export function useBenchmarkPoll(runId: string | null) {
  const [state, setState] = useState<RunState | null>(null);

  useEffect(() => {
    if (!runId) return;
    const id = runId;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function poll() {
      let summary: RunSummary | null = null;
      try {
        summary = await getBenchmark(id);
        if (cancelled) return;
        const results = summary.status === "completed" ? await getBenchmarkResults(id) : null;
        if (cancelled) return;
        const error = summary.status === "failed" ? summary.error ?? "Run failed" : null;
        setState({ id, summary, results, error });
        if (summary.status === "pending" || summary.status === "running") {
          timer = setTimeout(poll, POLL_MS);
        }
      } catch (e: unknown) {
        if (cancelled) return;
        const error = e instanceof Error ? e.message : "Poll failed";
        setState({ id, summary, results: null, error });
      }
    }

    void poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [runId]);

  return state?.id === runId ? state : { summary: null, results: null, error: null };
}
