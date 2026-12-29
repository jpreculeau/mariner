import { useEffect, useId, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Bot, HelpCircle, TriangleAlert } from "lucide-react";
import { ErrorLine } from "@/components/WhatToDo";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "@/components/ui/sonner";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { ROBOTS } from "@/hooks/use-robots";
import { api, type RobotName, type RobotsLook } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n, type TextKey } from "@/lib/i18n";

const WHY: Record<string, TextKey> = {
  // Nothing was begun.
  unreachable: "robots.why.unreachable",
  refused: "robots.why.refused",
  certificate: "robots.why.certificate",
  not_secured: "robots.why.not_secured",
  no_home_assistant: "robots.why.no_home_assistant",
  at_work_already: "robots.why.at_work_already",
  robot_not_ready: "robots.why.robot_not_ready",
  already_waiting: "robots.why.already_waiting",
  plate_moving: "robots.why.plate_moving",
  home_assistant_failed: "robots.why.home_assistant_failed",
  unknown_target: "robots.why.unknown_target",
  token_refused: "robots.why.token_refused",
  // It may have been.
  late: "robots.why.late",
  no_answer: "robots.why.no_answer",
  not_understood: "robots.why.not_understood",
};

/** Asked before a robot is: whether nothing is in its way. */
export function RobotDialog({
  robot,
  onClose,
}: {
  robot: RobotName;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const question = useId();
  const [failure, setFailure] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const ask = async () => {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      const look = await api.askRobot(robot.id);
      // One asked for before this would bring back what was.
      await queryClient.cancelQueries({ queryKey: ROBOTS });
      queryClient.setQueryData<RobotsLook>(ROBOTS, look);
      onClose();
    } catch (wrong) {
      if (!saidByThePage(wrong)) setFailure(wrong);
      setBusy(false);
    }
  };
  // Not while it is asked: closed then, it would look called off.
  const close = () => {
    if (!busy) onClose();
  };

  return (
    <Dialog open onOpenChange={close}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{robot.name}</DialogTitle>
          <DialogDescription className="pt-2 text-left text-base leading-relaxed text-foreground">
            {t("robots.ask.text")}
          </DialogDescription>
        </DialogHeader>
        <p className="flex gap-3 font-medium">
          <HelpCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden />
          <span id={question} className="min-w-0">
            {t("robots.ask.question")}
          </span>
        </p>
        <div role="alert" className="text-danger empty:absolute">
          {failure !== null && <ErrorLine error={failure} />}
        </div>
        <DialogFooter>
          {/* First, for a hasty Enter to move nothing. */}
          <Button
            type="button"
            variant="secondary"
            size="lg"
            autoFocus
            aria-describedby={question}
            aria-disabled={busy}
            onClick={close}
          >
            {t("start.notYet")}
          </Button>
          <Button type="button" size="lg" aria-disabled={busy} onClick={ask}>
            {t("robots.ask.yes")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** On the dashboard, with the printer at rest: what a robot can be asked. */
export function RobotButtons({
  look,
  onAsk,
}: {
  look: RobotsLook;
  onAsk: (robot: RobotName) => void;
}) {
  const { t } = useI18n();
  const title = useId();
  if (!look.robots.length) return null;
  return (
    <section aria-labelledby={title} className="card grid gap-3 p-4.5">
      <h2 id={title} className="text-lg font-semibold">
        {t("robots.title")}
      </h2>
      {look.robots.map((robot) => (
        <Button
          key={robot.id}
          variant="secondary"
          size="lg"
          className="h-auto min-h-11 whitespace-normal break-words"
          onClick={() => onAsk(robot)}
        >
          {robot.name}
        </Button>
      ))}
    </section>
  );
}

/** On the dashboard: the robot at work, or what somebody has to go and see. */
export function RobotAtWork({ look }: { look: RobotsLook }) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const underWay = useRef(false);
  const { working, ended } = look;
  const said = working?.why
    ? {
        ...working,
        text: "robots.stuck" as const,
        done: "robots.seen" as const,
      }
    : ended && {
        ...ended,
        text: "robots.notAsked" as const,
        done: "waiting.read" as const,
      };

  // The button goes with what it is about, and with it what has focus.
  const focus = useFocusWithin();
  useEffect(() => {
    if (!focus.lost()) return;
    focusContent();
    focus.forget();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [said?.id]);

  const seen = async (id: string) => {
    if (underWay.current) return;
    underWay.current = true;
    try {
      await api.robotSeen(id);
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
    } finally {
      // It is let go of a moment after it is said.
      await queryClient.invalidateQueries({ queryKey: ROBOTS });
      underWay.current = false;
    }
  };

  return (
    <div className={working || ended ? "mb-5" : undefined} {...focus.area}>
      {/* There before it has anything to say, so that it is read out. */}
      <div role="status">
        {working && !working.why && (
          <div className="card p-4.5">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <Bot className="h-5 w-5 shrink-0 text-signal-ink" aria-hidden />
              <span className="min-w-0 break-words">
                {t("robots.now", { name: working.name })}
              </span>
            </h2>
            <p className="mt-2 text-base leading-relaxed">
              {t("robots.meanwhile")}
            </p>
          </div>
        )}
      </div>
      <div role="alert">
        {said && (
          <div className="flex gap-3 rounded-lg border border-danger p-4">
            <TriangleAlert
              className="h-6 w-6 shrink-0 text-danger"
              aria-hidden
            />
            <div className="min-w-0">
              <p className="break-words font-semibold">
                {t(said.text, { name: said.name })}
              </p>
              <p className="mt-1 text-base leading-relaxed text-muted-foreground">
                {t(WHY[said.why ?? ""] ?? "robots.why.failed")}{" "}
                {working?.why && t("robots.untilSeen")}
              </p>
              <Button
                variant="secondary"
                className="mt-3"
                onClick={() => seen(said.id)}
              >
                {t(said.done)}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
