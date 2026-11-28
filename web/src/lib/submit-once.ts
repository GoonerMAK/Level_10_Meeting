"use client";

import { useRef } from "react";

import { isApiError } from "./api/errors";

const KEY_BYTES = 16;

export function newIdempotencyKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(KEY_BYTES));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export type SubmitOnce = {
  start: () => string | null;
  finish: (error: unknown) => void;
};

export function useSubmitOnce(): SubmitOnce {
  const busy = useRef(false);
  const key = useRef<string | null>(null);
  return {
    start: () => {
      if (busy.current) {
        return null;
      }
      busy.current = true;
      key.current ??= newIdempotencyKey();
      return key.current;
    },
    finish: (error) => {
      busy.current = false;
      if (error === null || isApiError(error)) {
        key.current = null;
      }
    },
  };
}
