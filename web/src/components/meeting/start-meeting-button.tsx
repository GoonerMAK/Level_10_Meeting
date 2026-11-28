"use client";

import { useState, type ComponentProps } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api/errors";
import { useStartMeeting } from "@/lib/api/meetings";

type StartMeetingButtonProps = {
  teamId: string;
  size: ComponentProps<typeof Button>["size"];
  onStarted?: () => void;
};

export function StartMeetingButton({ teamId, size, onStarted }: StartMeetingButtonProps) {
  const startMeeting = useStartMeeting(teamId);
  const [confirming, setConfirming] = useState(false);

  const start = async () => {
    try {
      await startMeeting.mutateAsync();
    } catch (error) {
      toast.error(errorMessage(error));
      return;
    }
    setConfirming(false);
    onStarted?.();
  };

  return (
    <>
      <Button size={size} onClick={() => setConfirming(true)}>
        Start meeting
      </Button>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title="Start the meeting for everyone?"
        description="Everyone on the team sees it and can join. It runs until the facilitator ends it."
        cancelLabel="Not now"
        confirmLabel="Start meeting"
        onConfirm={() => void start()}
        loading={startMeeting.isPending}
      />
    </>
  );
}
