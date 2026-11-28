"use client";

import { useMutation, useMutationState, type MutationKey } from "@tanstack/react-query";
import { useRef } from "react";

type LatestWinsOptions<Variables, Data> = {
  mutationKey: MutationKey;
  request: (variables: Variables) => Promise<Data>;
  onSuccess: (data: Data) => unknown;
};

export type SendLatest<Variables> = (variables: Variables, callbacks?: { onError?: (error: unknown) => void }) => void;

export function useLatestWins<Variables, Data>({
  mutationKey,
  request,
  onSuccess,
}: LatestWinsOptions<Variables, Data>): SendLatest<Variables> {
  const latest = useRef<Variables | null>(null);
  const mutation = useMutation({
    mutationKey,
    scope: { id: JSON.stringify(mutationKey) },
    mutationFn: (variables: Variables) => (variables === latest.current ? request(variables) : Promise.resolve(null)),
    onSuccess: (data) => (data === null ? undefined : onSuccess(data)),
  });
  return (variables, callbacks) => {
    latest.current = variables;
    mutation.mutate(variables, callbacks);
  };
}

export const useLatestPending = <Variables>(mutationKey: MutationKey): Variables | undefined =>
  useMutationState({
    filters: { mutationKey, status: "pending" },
    select: (mutation) => mutation.state.variables as Variables,
  }).at(-1);
