import { useEffect, useReducer, useState } from "react";
import type { Row } from "./forms";

type History = { scope: string; jobs: Row[] };
type Request = (path: string) => Promise<Row>;
const activeStatuses = new Set(["Queued", "Waiting for approval"]);

// Only poll while work can advance. Outbox deliveries are refreshed on demand.
function nextPoll(jobs: Row[]) {
  if (jobs.some((job) => job.status === "Queued")) return 4_000;
  if (jobs.some((job) => activeStatuses.has(job.status))) return 30_000;
  return null;
}

export function useOrderHistory(api: Request, scope: string, enabled: boolean) {
  const [history, setHistory] = useState<History | null>(null);
  const [failedScope, setFailedScope] = useState<string | null>(null);
  const [version, reloadJobs] = useReducer((current: number) => current + 1, 0);

  useEffect(() => {
    if (!enabled) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await api("/assist/orders");
        if (stopped) return;
        const delay = nextPoll(result.jobs);
        setHistory({ scope, jobs: result.jobs });
        setFailedScope(null);
        if (delay !== null) timer = setTimeout(poll, delay);
      } catch {
        if (!stopped) setFailedScope(scope);
      }
    }
    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [api, enabled, version, scope]);

  // A company change can render before the new request has completed.
  return {
    jobs: enabled && history?.scope === scope ? history.jobs : [],
    historyError: enabled && failedScope === scope,
    reloadJobs,
  };
}
