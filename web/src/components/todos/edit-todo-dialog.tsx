"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { TodoOwnerOptions } from "@/components/issues/add-todo-form";
import { useTeamContext } from "@/components/team/team-context";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { Todo } from "@/lib/api/client";
import { useUpdateTodo } from "@/lib/api/todos";
import { showServerErrors } from "@/lib/forms";
import { titleSchema } from "@/lib/validation";

const editTodoSchema = z.object({
  title: titleSchema,
  ownerId: z.string().min(1, "Choose an owner"),
  dueDate: z.iso.date("Choose a due date"),
});
type EditTodoForm = z.infer<typeof editTodoSchema>;

type EditTodoDialogProps = { todo: Todo; open: boolean; onOpenChange: (open: boolean) => void };

export function EditTodoDialog({ todo, open, onOpenChange }: EditTodoDialogProps) {
  const { teamId, todoOwners } = useTeamContext();
  const updateTodo = useUpdateTodo(teamId, todo.id);
  const form = useForm<EditTodoForm>({
    resolver: zodResolver(editTodoSchema),
    values: { title: todo.title, ownerId: todo.owner.id, dueDate: todo.due_date },
  });
  const { errors } = form.formState;
  const ids = { title: `edit-title-${todo.id}`, owner: `edit-owner-${todo.id}`, due: `edit-due-${todo.id}` };

  const submit = form.handleSubmit((values) =>
    updateTodo.mutate(values, {
      onSuccess: (saved) => {
        onOpenChange(false);
        toast.success("To-Do updated", { description: `${saved.title} · ${saved.owner.name}` });
      },
      onError: (error) => showServerErrors(form, error, { title: "title", owner_id: "ownerId", due_date: "dueDate" }),
    }),
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          <DialogHeader>
            <DialogTitle>Edit To-Do</DialogTitle>
            <DialogDescription>Fix the title, owner or due date.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="gap-3">
            <Field data-invalid={errors.title ? true : undefined}>
              <FieldLabel htmlFor={ids.title}>Title</FieldLabel>
              <Input id={ids.title} aria-invalid={errors.title ? true : undefined} {...form.register("title")} />
              <FieldError errors={[errors.title]} />
            </Field>
            <Field data-invalid={errors.ownerId ? true : undefined}>
              <FieldLabel htmlFor={ids.owner}>Owner</FieldLabel>
              <Controller
                control={form.control}
                name="ownerId"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id={ids.owner} aria-invalid={errors.ownerId ? true : undefined} className="w-full">
                      <SelectValue placeholder="Choose an owner" />
                    </SelectTrigger>
                    <SelectContent>
                      <TodoOwnerOptions owners={todoOwners} />
                    </SelectContent>
                  </Select>
                )}
              />
              <FieldError errors={[errors.ownerId]} />
            </Field>
            <Field data-invalid={errors.dueDate ? true : undefined}>
              <FieldLabel htmlFor={ids.due}>Due</FieldLabel>
              <Input id={ids.due} type="date" aria-invalid={errors.dueDate ? true : undefined} {...form.register("dueDate")} />
              <FieldError errors={[errors.dueDate]} />
              <FieldError errors={[errors.root?.server]} />
            </Field>
          </FieldGroup>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                Cancel
              </Button>
            </DialogClose>
            <Button type="submit" loading={updateTodo.isPending}>
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
