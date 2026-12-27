import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { FolderOpen, History, Printer, Settings } from "lucide-react";
import { PowerMenu } from "@/components/PowerMenu";
import { StatusIndicator } from "@/components/StatusIndicator";
import { usePrintStatus } from "@/hooks/use-print-status";
import { api, mapPrinterState } from "@/lib/api";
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
  const model = kept?.settings.printer_profile;
  // Written in the page by the server: there before the settings are.
  const written = document
    .querySelector('meta[name="printer-display-name"]')
    ?.getAttribute("content");
  const name =
    (kept ? kept.settings.printer_display_name : written) ||
    (model ? fullName(model) : "Mariner 2");

  return (
    // Neither stays in sight on a screen too low to show much beside them.
    <header className="sticky top-0 z-40 border-b bg-card [@media(max-height:24rem)]:static">
      <div className="container flex min-h-14 items-center justify-between gap-x-4 [@media(max-height:24rem)]:flex-wrap">
        <p className="min-w-0 truncate font-display text-lg font-bold">
          {name}
        </p>
        <nav
          aria-label={t("nav.main")}
          className="fixed inset-x-0 bottom-0 z-40 flex border-t bg-card pb-[env(safe-area-inset-bottom)] md:static md:gap-1 md:border-0 md:pb-0 [@media(max-height:24rem)]:static [@media(max-height:24rem)]:order-last [@media(max-height:24rem)]:w-full md:[@media(max-height:24rem)]:order-none md:[@media(max-height:24rem)]:w-auto"
        >
          {navItems.map((item) => {
            const isActive = pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex min-h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 px-1 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring md:min-h-9 md:flex-none md:flex-row md:gap-1.5 md:rounded-md md:px-3",
                  isActive
                    ? "text-primary underline underline-offset-4 md:bg-primary/10"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <item.icon
                  className="h-5 w-5 shrink-0 md:h-4 md:w-4"
                  aria-hidden
                />
                <span className="max-w-full truncate">{t(item.label)}</span>
              </Link>
            );
          })}
        </nav>
        <div className="flex shrink-0 items-center gap-2">
          {/* Not what Mariner last said once it has stopped answering. */}
          {data && !error && (
            <StatusIndicator status={mapPrinterState(data.state)} />
          )}
          <PowerMenu />
        </div>
      </div>
    </header>
  );
}
