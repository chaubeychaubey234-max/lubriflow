import { useEffect, useReducer, useState } from "react";
import type { Row } from "./forms";

type Request = (path: string) => Promise<Row>;

export function useOrderHistory(api: Request, scope: string, enabled: boolean) {
  const [history, setHistory] = useState<Row | null>(null);
  const [failed, setFailed] = useState("");
  const [version, reloadJobs] = useReducer((v: number) => v + 1, 0);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [page, setPage] = useState(0);
  const params = new URLSearchParams({
    ...filters,
    page: String(page),
  }).toString();
  useEffect(() => {
    if (!enabled) return;
    let stopped = false,
      failures = 0;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await api("/assist/orders?" + params);
        if (stopped) return;
        setHistory({ ...result, scope, params, checked: Date.now() });
        setFailed("");
        failures = 0;
        timer = setTimeout(
          poll,
          result.active.some((j: Row) => j.status === "Queued") ? 4000 : 30000,
        );
      } catch {
        if (stopped) return;
        setFailed(scope);
        timer = setTimeout(poll, Math.min(60000, 2000 * 2 ** failures++));
      }
    }
    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [api, scope, enabled, version, params]);
  const data = enabled && history?.scope === scope ? history : null;
  const jobs: Row[] = data?.params === params ? data.jobs : data?.active || [];
  return {
    jobs,
    historyError: failed === scope,
    reloadJobs,
    data,
    page,
    setPage,
    filters,
    filter: (name: string, value: string) => {
      setPage(0);
      setFilters((old) => ({ ...old, [name]: value }));
    },
  };
}
