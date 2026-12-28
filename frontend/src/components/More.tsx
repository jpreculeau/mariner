import { useRef, useState, type MouseEvent, type ReactNode } from "react";
import { Ellipsis, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

/** What is done now and then, out of the way of what is done every day: three
 * dots, whose name is read by a screen reader and shown under the pointer. */
export function More({
  label,
  busy,
  children,
}: {
  label: string;
  /** What is being done of it: nothing else until then. */
  busy?: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const picked = useRef(false);
  // Before what was picked is done: a window it opens gives focus back to
  // what had it, and what is in the menu goes with the menu.
  const pick = (event: MouseEvent) => {
    if (!(event.target as Element).closest("button:not([role])")) return;
    picked.current = true;
    trigger.current?.focus();
    setOpen(false);
  };
  return (
    <Popover open={open && !busy} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          ref={trigger}
          variant="secondary"
          size={busy ? "default" : "icon"}
          aria-disabled={busy !== undefined}
          aria-label={busy ? undefined : label}
          title={busy ? undefined : label}
        >
          {busy ? (
            <>
              <Loader2 className="animate-spin" aria-hidden />
              {busy}
            </>
          ) : (
            <Ellipsis aria-hidden />
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        collisionPadding={12}
        aria-label={label}
        onClickCapture={pick}
        onCloseAutoFocus={(event) => {
          // Focus is there already, or in the window that was opened.
          if (picked.current) event.preventDefault();
          picked.current = false;
        }}
        className="grid w-max max-w-[calc(100vw-1.5rem)] gap-1 rounded-md p-2"
      >
        {children}
      </PopoverContent>
    </Popover>
  );
}
