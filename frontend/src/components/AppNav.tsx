import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { FolderOpen, History, Printer, Settings } from "lucide-react";
import { HelpButton } from "@/components/Help";
import { Figurine } from "@/components/Figurine";
import { StatusIndicator } from "@/components/StatusIndicator";
import { usePlate } from "@/hooks/use-plate";
import { useRobots } from "@/hooks/use-robots";
import { useWaiting } from "@/hooks/use-waiting";
import { usePrintStatus } from "@/hooks/use-print-status";
import { api, mapPrinterState } from "@/lib/api";
import { hasJustEnded } from "@/lib/prints";
import { useI18n, type TextKey } from "@/lib/i18n";
import { fullName } from "@/lib/printerModels";
import { cn } from "@/lib/utils";

const navItems: { to: string; label: TextKey; icon: typeof Printer }[] = [
  { to: "/", label: "nav.dashboard", icon: Printer },
  { to: "/files", label: "nav.files", icon: FolderOpen },
  { to: "/history", label: "nav.history", icon: History },
  { to: "/settings", label: "nav.settings", icon: Settings },
];

/**
 * The bar at the top, which says which printer this is and what it does, and
 * the menu: under the thumb on a phone, in the bar on a wider screen.
 */
export function AppNav() {
  const { pathname } = useLocation();
  const { t } = useI18n();
  // The dashboard asks often enough for both.
  const { data, error } = usePrintStatus(pathname === "/" ? false : 10_000);
  const { data: kept } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings(),
  });
  const status = data && !error ? mapPrinterState(data.state) : null;
  // What it made is still on the plate: not ready for another.
  const { data: last } = useQuery({
    queryKey: ["lastPrint"],
    queryFn: () => api.lastPrint(),
    refetchInterval: pathname === "/" ? false : 10_000,
    enabled: status === "idle",
  });
  const over =
    status === "idle" &&
    last &&
    last.outcome !== "unknown" &&
    hasJustEnded(last)
      ? last.outcome
      : null;
  // Ready, but not for anything else.
  const { data: queue } = useWaiting();
  const waits = status === "idle" && (queue?.waiting || queue?.sending);
  const plate = usePlate(!!data && !data.only_watched);
  // It may answer nothing meanwhile.
  const moves = (status === "idle" || status === "offline") && plate?.moving;
  const robots = useRobots();
  const works = (status === "idle" || status === "offline") && robots?.working;
  const model = kept?.settings.printer_profile;
  // Written in the page by the server: there before the settings are.
  const written = document
    .querySelector('meta[name="printer-display-name"]')
    ?.getAttribute("content");
  const name =
    (kept ? kept.settings.printer_display_name : written) ||
    (model ? fullName(model) : "Meepearl");

  return (
    // Neither stays in sight on a screen too low to show much beside them.
    <header className="sticky top-0 z-40 bg-background [@media(max-height:24rem)]:static">
      <div className="container flex min-h-16 items-center gap-x-4 lg:flex-wrap lg:gap-y-1 lg:py-2 [@media(max-height:24rem)]:flex-wrap">
        <div className="flex min-w-[30%] flex-1 items-center gap-1.5 [@media(max-width:22rem)]:min-w-[38%] lg:min-w-0 lg:max-w-64 lg:flex-none">
          <Figurine small className="-ml-1.5 h-8 shrink-0" />
          <p className="line-clamp-2 min-w-0 font-display text-xl font-semibold leading-tight [overflow-wrap:anywhere] [@media(max-width:22rem)]:text-base">
            {name}
          </p>
        </div>
        <nav
          aria-label={t("nav.main")}
          className="fixed inset-x-3.5 bottom-[calc(0.875rem+env(safe-area-inset-bottom))] z-40 mx-auto flex max-w-xl rounded-lg border bg-card p-1.5 shadow-lg lg:static lg:mx-0 lg:max-w-none lg:gap-1 lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none [@media(max-height:24rem)]:static [@media(max-height:24rem)]:order-last [@media(max-height:24rem)]:w-full lg:[@media(max-height:24rem)]:order-none lg:[@media(max-height:24rem)]:w-auto"
        >
          {navItems.map((item) => {
            const isActive =
              pathname === item.to || pathname.startsWith(`${item.to}/`);
            return (
              <Link
                key={item.to}
                to={item.to}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex min-h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 rounded-md border-2 border-transparent text-[min(0.875rem,4vw)] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring lg:min-h-11 lg:flex-none lg:flex-row lg:gap-2 lg:rounded-lg lg:px-4 lg:text-base",
                  isActive
                    ? "chosen"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <item.icon className="h-5 w-5 shrink-0" aria-hidden />
                <span className="max-w-full truncate">{t(item.label)}</span>
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex min-w-0 items-center gap-1 lg:shrink-0">
          {/* Not what Meepearl last said once it has stopped answering. */}
          {status && (
            <StatusIndicator
              status={
                moves
                  ? "moving"
                  : works
                    ? "robot"
                    : waits
                      ? "waiting"
                      : (over ?? status)
              }
            />
          )}
          <HelpButton />
        </div>
      </div>
    </header>
  );
}
