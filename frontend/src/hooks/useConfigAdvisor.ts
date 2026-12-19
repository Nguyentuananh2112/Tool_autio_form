import { useCallback, useRef, useState } from 'react';

import { type ApiError, toApiError } from '@/api/client';
import { advisorApi, type SuggestConfigInput } from '@/api/endpoints';
import type { ConfigSuggestionResponse } from '@/types/advisor';
import type { KeyAttempt } from '@/types/logic';

export interface QuotaBlock {
  message: string;
  keys: KeyAttempt[];
}

/** Gọi POST /forms/{id}/suggest-config; hết lượt AI (429) → mở hộp thoại dán key rồi tự chạy tiếp. */
export function useConfigAdvisor(formId: string) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<ConfigSuggestionResponse | null>(null);
  const [quota, setQuota] = useState<QuotaBlock | null>(null);
  const lastInput = useRef<SuggestConfigInput | null>(null);

  const analyze = useCallback(async (input: SuggestConfigInput) => {
    lastInput.current = input;
    setBusy(true);
    setError(null);
    setQuota(null);
    try {
      const response = await advisorApi.suggest(formId, input);
      setResult(response);
      return response;
    } catch (err) {
      const apiErr = toApiError(err);
      if (apiErr.code === 'AI_KEYS_UNAVAILABLE') {
        const keys = Array.isArray(apiErr.details.keys) ? (apiErr.details.keys as KeyAttempt[]) : [];
        setQuota({ message: apiErr.message, keys });
      } else {
        setError(apiErr);
      }
      return null;
    } finally {
      setBusy(false);
    }
  }, [formId]);

  const retryAfterKeySaved = useCallback(() => {
    setQuota(null);
    if (lastInput.current) void analyze(lastInput.current);
  }, [analyze]);

  const reset = useCallback(() => {
    setResult(null);
    setError(null);
    setQuota(null);
  }, []);

  return { busy, error, result, quota, analyze, retryAfterKeySaved, dismissQuota: () => setQuota(null), reset };
}
