"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./client";
import { ensureOk, readData } from "./errors";
import { useLatestPending, useLatestWins } from "./latest-wins";
import { queryKeys } from "./query-keys";

export const useTodos = (teamId: string) =>
  useQuery({
    queryKey: queryKeys.teamData(teamId, "todos"),
    queryFn: () => readData(api.GET("/api/teams/{team_id}/todos", { params: { path: { team_id: teamId } } })),
  });

type DoneChoice = { done: boolean };

export function useSetTodoDone(teamId: string, todoId: string) {
  const queryClient = useQueryClient();
  return useLatestWins({
    mutationKey: queryKeys.todoDone(todoId),
    request: ({ done }: DoneChoice) => {
      const options = { params: { path: { todo_id: todoId } } };
      return readData(done ? api.POST("/api/todos/{todo_id}/done", options) : api.POST("/api/todos/{todo_id}/undo", options));
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.teamData(teamId, "todos") }),
  });
}

export const usePendingDone = (todoId: string): boolean | undefined =>
  useLatestPending<DoneChoice>(queryKeys.todoDone(todoId))?.done;

export type TodoCorrection = { title: string; ownerId: string; dueDate: string };

export function useUpdateTodo(teamId: string, todoId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ title, ownerId, dueDate }: TodoCorrection) =>
      readData(
        api.PATCH("/api/todos/{todo_id}", {
          params: { path: { todo_id: todoId } },
          body: { title, owner_id: ownerId, due_date: dueDate },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.teamData(teamId, "todos") }),
  });
}

export function useDeleteTodo(teamId: string, todoId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => ensureOk(api.DELETE("/api/todos/{todo_id}", { params: { path: { todo_id: todoId } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.teamData(teamId, "todos") }),
  });
}
