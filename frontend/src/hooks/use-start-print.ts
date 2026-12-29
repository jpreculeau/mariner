import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "@/components/ui/sonner";
import { api, ApiError, type Started, type WarmthQuestion } from "@/lib/api";
import { PLATE } from "@/hooks/use-plate";
import { useI18n } from "@/lib/i18n";
import { WAITING } from "@/lib/prints";

interface Told {
  /** Whether to pause to see that it holds; as the settings say if not told. */
  adhesion?: boolean;
  /** What to do though the temperature is not the one that was set. */
  warmth?: "wait" | "ignore";
  /** In how many seconds it is to be over, where it is to start later. */
  finishIn?: number;
  /** For how many minutes the resin is stirred first, if it is. */
  stir?: number;
}

/** Starts the print of a file, once however often it is asked. */
export function useStartPrint({
  path,
  onStarted,
  onRefused,
}: {
  /** The file on screen; null once it is no longer. */
  path: string | null;
  onStarted: () => void;
  onRefused: (failure: unknown, path: string) => void;
}) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const [starting, setStarting] = useState(false);
  // It is too cold, for one: whether to wait or to print all the same.
  const [question, setQuestion] = useState<WarmthQuestion | null>(null);
  // Known at once, where `starting` is only once the page is drawn again.
  const underWay = useRef(false);
  // An answer can come seconds later: the words, and the file, of then.
  const now = useRef({ t, path });
  now.current = { t, path };
  useEffect(() => setQuestion(null), [path]);

  const start = async ({ adhesion, warmth, finishIn, stir }: Told = {}) => {
    if (path === null || underWay.current) return;
    underWay.current = true;
    setStarting(true);
    let said: Started | void;
    try {
      said = await api.printerCommand(
        "start_print",
        path,
        adhesion,
        warmth,
        finishIn,
        stir,
      );
    } catch (failure) {
      const asked =
        !warmth && failure instanceof ApiError ? failure.question : undefined;
      if (!asked) onRefused(failure, path);
      else if (now.current.path === path) setQuestion(asked);
      return;
    } finally {
      underWay.current = false;
      setStarting(false);
    }
    queryClient.invalidateQueries({ queryKey: WAITING });
    if (said?.stirring) queryClient.invalidateQueries({ queryKey: PLATE });
    toast.success(
      now.current.t(
        finishIn !== undefined
          ? "finish.planned"
          : warmth === "wait"
            ? stir
              ? "warmth.waiting.stir"
              : "warmth.waiting"
            : said?.sending
              ? "sending.title"
              : said?.stirring
                ? "stir.first.now"
                : "print.started",
      ),
    );
    onStarted();
  };

  return { start, starting, question };
}
