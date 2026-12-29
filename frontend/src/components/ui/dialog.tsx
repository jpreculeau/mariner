import * as React from "react";
import { toast as sonner } from "sonner";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

/**
 * What had focus when a dialog opened, to give it back when it closes.
 * The dialogs of this page are opened by the page, not by a trigger of
 * their own: left alone, focus would fall to the top of the page.
 */
const OpenerContext =
  React.createContext<React.MutableRefObject<Element | null> | null>(null);

const Dialog = ({
  open,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Root>) => {
  const opener = React.useRef<Element | null>(null);
  const wasOpen = React.useRef(false);
  // Noted as the dialog is told to open, before anything in it is shown:
  // a field that takes focus at once would otherwise pass for the opener.
  if (open && !wasOpen.current) opener.current = document.activeElement;
  wasOpen.current = Boolean(open);
  return (
    <OpenerContext.Provider value={opener}>
      <DialogPrimitive.Root open={open} {...props} />
    </OpenerContext.Provider>
  );
};

const DialogTrigger = DialogPrimitive.Trigger;

const DialogPortal = DialogPrimitive.Portal;

const DialogClose = DialogPrimitive.Close;

const DialogOverlay = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Overlay>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Overlay>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Overlay
    ref={ref}
    className={cn(
      "fixed inset-0 z-50 bg-black/80 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0",
      className,
    )}
    {...props}
  />
));
DialogOverlay.displayName = DialogPrimitive.Overlay.displayName;

const DialogContent = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Content>
>(
  (
    {
      className,
      children,
      onOpenAutoFocus,
      onCloseAutoFocus,
      onInteractOutside,
      onEscapeKeyDown,
      ...props
    },
    ref,
  ) => {
    const { t } = useI18n();
    const noted = React.useContext(OpenerContext);
    const own = React.useRef<Element | null>(null);
    const opener = noted ?? own;
    return (
      <DialogPortal>
        <DialogOverlay />
        <DialogPrimitive.Content
          ref={ref}
          className={cn(
            "fixed left-[50%] top-[50%] z-50 grid max-h-[calc(100dvh-2rem)] w-[calc(100%-1.5rem)] max-w-lg translate-x-[-50%] translate-y-[-50%] gap-4 overflow-y-auto rounded-lg border bg-card p-6 shadow-lg duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[state=closed]:slide-out-to-left-1/2 data-[state=closed]:slide-out-to-top-[48%] data-[state=open]:slide-in-from-left-1/2 data-[state=open]:slide-in-from-top-[48%]",
            className,
          )}
          onOpenAutoFocus={(event) => {
            // For a dialog that opens by itself: before focus moves in.
            if (!noted) own.current = document.activeElement;
            onOpenAutoFocus?.(event);
          }}
          onEscapeKeyDown={(event) => {
            // A message above the dialog goes first: the keyboard cannot
            // reach it while the dialog holds focus, and it can cover the
            // dialog's buttons.
            if (
              document.querySelector(
                '[data-sonner-toast]:not([data-removed="true"])',
              )
            ) {
              event.preventDefault();
              sonner.dismiss();
            }
            onEscapeKeyDown?.(event);
          }}
          onInteractOutside={(event) => {
            // A message shown above the dialog is not the page behind it:
            // dismissing one leaves the dialog as it is.
            const on = event.target;
            if (on instanceof Element && on.closest("[data-sonner-toaster]")) {
              event.preventDefault();
            }
            onInteractOutside?.(event);
          }}
          onCloseAutoFocus={(event) => {
            onCloseAutoFocus?.(event);
            if (event.defaultPrevented) return;
            event.preventDefault();
            const was = opener.current;
            const back =
              was instanceof HTMLElement &&
              was.isConnected &&
              was !== document.body
                ? was
                : document.getElementById("content");
            back?.focus();
          }}
          {...props}
        >
          {children}
          <DialogPrimitive.Close className="absolute right-3 top-3 flex h-11 w-11 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:pointer-events-none">
            <X className="h-4 w-4" aria-hidden />
            <span className="sr-only">{t("common.close")}</span>
          </DialogPrimitive.Close>
        </DialogPrimitive.Content>
      </DialogPortal>
    );
  },
);
DialogContent.displayName = DialogPrimitive.Content.displayName;

const DialogHeader = ({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) => (
  <div
    className={cn("flex flex-col space-y-1.5 pr-8 text-left", className)}
    {...props}
  />
);
DialogHeader.displayName = "DialogHeader";

const DialogFooter = ({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) => (
  <div
    className={cn(
      // The way out comes first, for the keyboard: under a thumb, it is last.
      "flex flex-col-reverse gap-2 sm:flex-row sm:justify-end",
      className,
    )}
    {...props}
  />
);
DialogFooter.displayName = "DialogFooter";

const DialogTitle = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Title>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Title>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Title
    ref={ref}
    className={cn(
      // A file name has no space to break at.
      "text-xl font-semibold leading-snug [overflow-wrap:anywhere]",
      className,
    )}
    {...props}
  />
));
DialogTitle.displayName = DialogPrimitive.Title.displayName;

const DialogDescription = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Description>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Description>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Description
    ref={ref}
    className={cn(
      "text-base leading-relaxed text-muted-foreground [overflow-wrap:anywhere]",
      className,
    )}
    {...props}
  />
));
DialogDescription.displayName = DialogPrimitive.Description.displayName;

export {
  Dialog,
  DialogPortal,
  DialogOverlay,
  DialogClose,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogFooter,
  DialogTitle,
  DialogDescription,
};
