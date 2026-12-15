"use client";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";

type Result<T> = { key: string; data?: T; error?: ApiError };

/** Простой загрузчик: данные, ошибка, повтор. path=null — не грузить. */
export function useApi<T>(path: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result<T> | null>(null);
  const key = `${path}#${attempt}`;
  useEffect(() => {
    if (!path) return;
    let alive = true;
    api<T>(path)
      .then((data) => alive && setResult({ key, data }))
      .catch((error: ApiError) => alive && setResult({ key, error }));
    return () => {
      alive = false;
    };
  }, [path, key]);
  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  const fresh = result?.key === key;
  return {
    data: fresh ? result.data : undefined,
    error: fresh ? result.error : undefined,
    loading: !!path && !fresh,
    retry,
  };
}
