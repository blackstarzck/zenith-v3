import { useCallback, useEffect, useRef, useState } from "react";

interface PollingState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  refresh: () => Promise<void>;
}

type EqualityFn<T> = (prev: T | null, next: T) => boolean;

export function usePollingResource<T>(
  fetcher: (signal?: AbortSignal) => Promise<T>,
  intervalMs: number,
  isEqual?: EqualityFn<T>
): PollingState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const mountedRef = useRef<boolean>(true);
  const controllerRef = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    try {
      const next = await fetcher(controller.signal);
      if (!mountedRef.current) return;
      setData((prev) => {
        if (isEqual && isEqual(prev, next)) {
          return prev;
        }
        return next;
      });
      setError(null);
    } catch (err) {
      if (!mountedRef.current) return;
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setError(err instanceof Error ? err.message : "Unknown polling error");
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, [fetcher, isEqual]);

  useEffect(() => {
    mountedRef.current = true;
    void refresh();
    const id = window.setInterval(() => {
      void refresh();
    }, intervalMs);
    return () => {
      mountedRef.current = false;
      controllerRef.current?.abort();
      window.clearInterval(id);
    };
  }, [intervalMs, refresh]);

  return { data, error, loading, refresh };
}
