import { useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocation } from "react-router";
import {
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Loader2,
  Search,
} from "lucide-react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogPortal } from "@/components/ui/dialog";
import { focusContent } from "@/hooks/use-focus-within";
import {
  guideContents,
  guidePage,
  NoGuide,
  searchGuide,
  type GuidePage,
} from "@/lib/guide";
import {
  closeHelp,
  helpHere,
  helpIn,
  helpPlace,
  openHelp,
  type HelpAt,
} from "@/lib/help";
import { useI18n } from "@/lib/i18n";

/** Opens the help on the screen that is shown, or at a place of the guide. */
export function HelpButton({ at = "home" }: { at?: HelpAt }) {
  const { t } = useI18n();
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={t("help.open")}
      onClick={() => openHelp(at)}
    >
      <CircleHelp className="!h-6 !w-6" aria-hidden />
    </Button>
  );
}

/**
 * The guide of the version that is installed, which Meepearl serves itself:
 * it is read without the Internet. Laid over the page, which stays as it was.
 */
export function Help() {
  const { pathname, search } = useLocation();
  const at = helpIn(search);
  const { t } = useI18n();
  const place = at && at !== "home" ? helpPlace(at) : null;
  const opener = useRef<Element | null>(null);
  return (
    <Dialog open={at !== null} onOpenChange={closeHelp}>
      <DialogPortal>
        <DialogPrimitive.Content
          aria-describedby={undefined}
          className="fixed inset-0 z-50 flex flex-col bg-background text-foreground focus:outline-none"
          onOpenAutoFocus={(event) => {
            opener.current = document.activeElement;
            event.preventDefault();
            (event.currentTarget as HTMLElement).focus();
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            const was = opener.current;
            // What had led here may have gone since: a message, say.
            if (was instanceof HTMLElement && was.isConnected) was.focus();
            else focusContent();
          }}
        >
          <div className="container flex min-h-16 shrink-0 flex-wrap items-center justify-between gap-x-3 py-2">
            <DialogPrimitive.Title className="font-display text-2xl font-semibold">
              {t("help.title")}
            </DialogPrimitive.Title>
            <div className="flex flex-wrap items-center gap-2">
              {place && (
                <Button
                  variant="ghost"
                  className="gap-1"
                  onClick={() => openHelp("home")}
                >
                  <ChevronLeft className="h-5 w-5" aria-hidden />
                  {t("help.all")}
                </Button>
              )}
              <DialogPrimitive.Close asChild>
                <Button variant="secondary">{t("common.close")}</Button>
              </DialogPrimitive.Close>
            </div>
          </div>
          {place ? (
            <Reading key={place.page} page={place.page} id={place.id} />
          ) : (
            <Contents here={helpHere(pathname)} />
          )}
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  );
}

const SCROLLS = "container min-h-0 flex-1 overflow-y-auto pb-10";

/** Until the guide is there, or why it is not. */
function Meanwhile({ error }: { error: unknown }) {
  const { t } = useI18n();
  return error ? (
    <p role="alert" className="py-6 text-base leading-relaxed">
      {t(error instanceof NoGuide ? "help.missing" : "help.failed")}
    </p>
  ) : (
    <p role="status" className="flex items-center gap-2 py-6">
      <Loader2 className="h-5 w-5 animate-spin text-signal-ink" aria-hidden />
      {t("help.loading")}
    </p>
  );
}

/** A page of the guide, at the place that was asked for. */
function Reading({ page, id }: { page: string; id?: string }) {
  const { lang } = useI18n();
  const { data, error } = useQuery({
    queryKey: ["guide", lang, page],
    queryFn: () => guidePage(lang, page),
    staleTime: Infinity,
    retry: false,
  });
  const text = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!data || !text.current) return;
    const place = id
      ? text.current.querySelector<HTMLElement>(`[id="${CSS.escape(id)}"]`)
      : null;
    const to = place ?? text.current;
    to.tabIndex = -1;
    to.scrollIntoView({ block: "start" });
    to.focus({ preventScroll: true });
    if (!place) return;
    place.classList.add("guide-asked");
    return () => place.classList.remove("guide-asked");
  }, [data, id]);
  const follow = (event: MouseEvent) => {
    const link = (event.target as Element).closest("a");
    const to = link && helpIn(link.getAttribute("href") ?? "");
    if (!to || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    openHelp(to);
  };
  return (
    <div className={SCROLLS}>
      {data ? (
        <div
          ref={text}
          className="guide"
          onClick={follow}
          // The pages of the documentation, made with the package and
          // served by Meepearl: nothing in them comes from elsewhere.
          dangerouslySetInnerHTML={{ __html: data }}
        />
      ) : (
        <Meanwhile error={error} />
      )}
    </div>
  );
}

function Places({ places }: { places: Place[] }) {
  return (
    <ul className="card divide-y">
      {places.map(({ at, title, extract }) => (
        <li key={at}>
          <a
            href={`?help=${at}`}
            className="flex min-h-14 items-center gap-3 px-4.5 py-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            onClick={(event) => {
              if (event.ctrlKey || event.metaKey || event.shiftKey) return;
              event.preventDefault();
              openHelp(at);
            }}
          >
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">{title}</span>
              {extract && (
                <span className="block text-sm leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">
                  {extract}
                </span>
              )}
            </span>
            <ChevronRight
              className="h-5 w-5 shrink-0 text-muted-foreground"
              aria-hidden
            />
          </a>
        </li>
      ))}
    </ul>
  );
}

interface Place {
  at: HelpAt;
  title: string;
  extract?: string;
}

/** By their own titles, which are in the language of the reader. */
function titled(pages: GuidePage[], places: HelpAt[]): Place[] {
  return places.flatMap((at) => {
    const { page, id } = helpPlace(at)!;
    const sections = pages.find((one) => one.page === page)?.sections;
    const section = id
      ? sections?.find(({ ids }) => ids.includes(id))
      : sections?.[0];
    return section ? [{ at, title: section.title }] : [];
  });
}

/** What there is to read about this screen, then all of the guide. */
function Contents({ here }: { here: HelpAt[] }) {
  const { t, lang } = useI18n();
  const { data, error } = useQuery({
    queryKey: ["guide", lang],
    queryFn: () => guideContents(lang),
    staleTime: Infinity,
    retry: false,
  });
  const [wanted, setWanted] = useState("");
  const looking = wanted.trim().length > 1;
  const found = useMemo(
    () => (data && looking ? searchGuide(data, wanted) : []),
    [data, looking, wanted],
  );
  if (!data) {
    return (
      <div className={SCROLLS}>
        <Meanwhile error={error} />
      </div>
    );
  }
  return (
    <div className={`${SCROLLS} grid content-start gap-5`}>
      <div className="relative pt-1">
        <Search
          className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground"
          aria-hidden
        />
        <input
          type="search"
          maxLength={200}
          value={wanted}
          aria-label={t("help.search")}
          placeholder={t("help.search")}
          onChange={(event) => setWanted(event.target.value)}
          className="h-12 w-full rounded-lg border border-input bg-card pl-12 pr-4 text-base focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
      </div>
      <p role="status" className={found.length ? "sr-only" : "empty:absolute"}>
        {looking &&
          (found.length === 0
            ? t("help.none")
            : found.length === 1
              ? t("help.found.one")
              : t("help.found.many", { count: found.length }))}
      </p>
      {looking ? (
        found.length > 0 && <Places places={found} />
      ) : (
        <>
          <section className="grid gap-2" aria-labelledby="help-here">
            <h2 id="help-here" className="text-lg font-semibold">
              {t("help.here")}
            </h2>
            <Places places={titled(data, here)} />
          </section>
          <section className="grid gap-2" aria-labelledby="help-guide">
            <h2 id="help-guide" className="text-lg font-semibold">
              {t("help.guide")}
            </h2>
            <Places
              places={titled(
                data,
                data.map(({ page }) => page),
              )}
            />
          </section>
        </>
      )}
    </div>
  );
}
