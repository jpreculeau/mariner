import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent, ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocation, useNavigate, useParams } from "react-router";
import {
  Cpu,
  Droplets,
  FolderOpen,
  KeyRound,
  Loader2,
  LogOut,
  Palette,
  Plug,
  Printer,
  RotateCcw,
  TriangleAlert,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { AccessKeys } from "@/components/AccessKeys";
import { Appearance } from "@/components/Appearance";
import { Backup } from "@/components/Backup";
import { Computer } from "@/components/Computer";
import { Diagnostics } from "@/components/Diagnostics";
import { Cameras } from "@/components/Cameras";
import { HomeAssistant } from "@/components/HomeAssistant";
import { HomeKit } from "@/components/HomeKit";
import { MobileApps } from "@/components/MobileApps";
import { RobotSettings } from "@/components/RobotSettings";
import { Mqtt } from "@/components/Mqtt";
import { OneTimeCode } from "@/components/OneTimeCode";
import { SignIns } from "@/components/SignIns";
import { Upkeep } from "@/components/Upkeep";
import { Updates } from "@/components/Updates";
import { Resins } from "@/components/Resins";
import { PrinterLinkForm } from "@/components/PrinterLinkForm";
import { PrinterProfile } from "@/components/PrinterProfile";
import { PasswordField } from "@/components/PasswordField";
import { toast } from "@/components/ui/sonner";
import {
  api,
  ApiError,
  type Restored,
  type Settings as Kept,
  type SettingsResponse,
} from "@/lib/api";
import { useAccess } from "@/lib/access";
import { cn } from "@/lib/utils";
import { ErrorLine } from "@/components/WhatToDo";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { MinutesOption } from "@/components/MinutesOption";
import { StirWhen } from "@/components/StirWhen";
import { printerChanged } from "@/lib/printerModels";
import { useI18n, type TextKey } from "@/lib/i18n";
import { useIsWide } from "@/hooks/use-is-wide";
import { useUpkeep } from "@/hooks/use-upkeep";
import { usePageTitle } from "@/hooks/use-page-title";

const KEY = ["settings"];
// How often, and how many times, Meepearl is asked whether it is back
// from a restart: a minute in all.
const BACK_EVERY_MS = 1500;
const BACK_WITHIN_TRIES = 40;

type Switch =
  "uvtools_enabled" | "sdcp_enabled" | "assume_printer_off" | "adhesion_check";

/** The tabs of the settings, by the end of their address. */
const TABS = {
  upkeep: { title: "upkeep.title", icon: Wrench },
  printer: { title: "settings.printer", icon: Printer },
  equipment: { title: "equipment.title", icon: Plug },
  resins: { title: "resins.title", icon: Droplets },
  files: { title: "settings.files", icon: FolderOpen },
  access: { title: "settings.access", icon: KeyRound },
  appearance: { title: "appearance.open", icon: Palette },
  computer: { title: "power.heading", icon: Cpu },
} satisfies Record<string, { title: TextKey; icon: LucideIcon }>;

type Tab = keyof typeof TABS;
const NAMES = Object.keys(TABS) as Tab[];

/** The tabs: a column beside what they show, a row above it on a phone. */
function Tabs({ tab }: { tab: Tab }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const wide = useIsWide();
  const list = useRef<HTMLDivElement>(null);
  const { data: upkeep } = useUpkeep();
  const due = upkeep?.parts.some((part) => part.due);

  // From further down, what is opened would show its middle, and the title
  // of the tab be out of sight.
  const shown = useRef(tab);
  const { hash } = useLocation();
  useEffect(() => {
    if (shown.current === tab) return;
    shown.current = tab;
    if (hash) return;
    const panel = document.getElementById(`panel-${tab}`);
    if (panel && panel.getBoundingClientRect().top < 0) window.scrollTo(0, 0);
  }, [tab, hash]);

  // In the middle of the row, with those beside it in sight.
  useEffect(() => {
    const row = list.current;
    const active = row?.querySelector<HTMLElement>('[aria-selected="true"]');
    if (!row || !active) return;
    row.scrollLeft =
      active.offsetLeft - (row.clientWidth - active.offsetWidth) / 2;
  }, [tab, wide]);

  const onKeyDown = (event: KeyboardEvent) => {
    const at = NAMES.indexOf(tab);
    const to = {
      [wide ? "ArrowDown" : "ArrowRight"]: at + 1,
      [wide ? "ArrowUp" : "ArrowLeft"]: at - 1 + NAMES.length,
      Home: 0,
      End: NAMES.length - 1,
    }[event.key];
    // With one of these held, it is for the browser: Alt and left goes back.
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (to === undefined) return;
    event.preventDefault();
    const name = NAMES[to % NAMES.length];
    // One step back leaves the settings, however many were gone through.
    navigate(`/settings/${name}`, { replace: true });
    document.getElementById(`tab-${name}`)?.focus({ preventScroll: true });
  };

  return (
    <div
      ref={list}
      role="tablist"
      aria-label={t("settings.heading")}
      aria-orientation={wide ? "vertical" : "horizontal"}
      onKeyDown={onKeyDown}
      className="tabs relative -mx-4 mb-4 flex gap-1.5 overflow-x-auto py-1 pl-4 pr-8 lg:sticky lg:top-24 lg:mx-0 lg:mb-0 lg:flex-col lg:self-start lg:overflow-visible lg:rounded-lg lg:bg-card lg:p-2"
    >
      {NAMES.map((name) => {
        const { title, icon: Icon } = TABS[name];
        const active = name === tab;
        return (
          <button
            key={name}
            type="button"
            role="tab"
            id={`tab-${name}`}
            aria-selected={active}
            aria-controls={`panel-${name}`}
            tabIndex={active ? 0 : -1}
            onClick={() => navigate(`/settings/${name}`)}
            className={cn(
              "flex min-h-[2.875rem] shrink-0 items-center gap-2 whitespace-nowrap rounded-full border-2 border-transparent px-4 font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring lg:min-h-[3.125rem] lg:rounded-md",
              active
                ? "chosen"
                : "bg-secondary text-muted-foreground hover:text-foreground lg:bg-transparent",
            )}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden />
            {t(title)}
            {name === "upkeep" && due && (
              <>
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full bg-warning"
                  aria-hidden
                />{" "}
                <span className="sr-only">{t("upkeep.isDue")}</span>
              </>
            )}
          </button>
        );
      })}
    </div>
  );
}

/** What one tab shows. Drawn once it is opened, and kept from then on: what
 * was typed is still there on the way back. */
function Panel({
  name,
  tab,
  children,
}: {
  name: Tab;
  tab: Tab;
  children: ReactNode;
}) {
  const [opened, setOpened] = useState(false);
  const active = name === tab;
  if (active && !opened) setOpened(true);
  return (
    <div
      role="tabpanel"
      id={`panel-${name}`}
      aria-labelledby={`tab-${name}`}
      hidden={!active}
      className={cn("min-w-0 gap-3", active && "grid")}
    >
      {(active || opened) && children}
    </div>
  );
}

/** A part of the settings. */
function Part({
  title,
  id,
  under,
  children,
}: {
  title: string;
  /** For a link to lead to it. */
  id?: string;
  /** Alone under a tab of the same name: said there. */
  under?: boolean;
  children: ReactNode;
}) {
  return (
    <section id={id} className="card grid scroll-mt-28 gap-4 p-4.5">
      <h2
        id={id && `${id}-title`}
        tabIndex={id ? -1 : undefined}
        className={cn(
          "rounded-sm text-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          under && "sr-only",
        )}
      >
        {title}
      </h2>
      {children}
    </section>
  );
}

export default function Settings() {
  const { t, lang } = useI18n();
  const { tab: named } = useParams();
  const { hash } = useLocation();
  const tab =
    NAMES.find((name) => name === named) ??
    // Where the diagnostics were before there were tabs.
    (hash === "#diagnostics" ? "computer" : NAMES[0]);
  usePageTitle(`${t(TABS[tab].title)} · ${t("title.settings")}`);
  const queryClient = useQueryClient();
  const { signOut } = useAccess();
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.settings(),
  });
  // What is being kept: one change at a time.
  const [saving, setSaving] = useState<keyof Kept | null>(null);
  const underWay = useRef(false);
  const [restarting, setRestarting] = useState(false);
  // What came of the last backup put back, and how many were: held here, as
  // the parts of the page can go for as long as Meepearl does not answer.
  const [restored, setRestored] = useState<Restored | null>(null);
  const [replaced, setReplaced] = useState(0);

  // A link from the dashboard leads to one of the parts, once there is a
  // page: to see, and, for a keyboard or a reader, to read from. Done a
  // moment later: otherwise the page takes focus for itself (see App), when
  // the settings are already known, and that scrolls back to its top.
  const loaded = data !== undefined;
  useEffect(() => {
    if (!loaded || hash !== "#diagnostics") return;
    const later = setTimeout(() => {
      document.getElementById("diagnostics")?.scrollIntoView();
      document
        .getElementById("diagnostics-title")
        ?.focus({ preventScroll: true });
    });
    return () => clearTimeout(later);
  }, [loaded, hash]);

  const [name, setName] = useState("");
  const shownName = data?.settings.printer_display_name ?? "";
  useEffect(() => setName(shownName), [shownName, replaced]);

  const keep = async (changes: Partial<Kept>) => {
    if (underWay.current) return;
    underWay.current = true;
    setSaving(Object.keys(changes)[0] as keyof Kept);
    try {
      const before = queryClient.getQueryData<SettingsResponse>(KEY);
      const kept = await api.saveSettings(changes);
      queryClient.setQueryData<SettingsResponse>(KEY, kept);
      if ("printer_profile" in changes) {
        printerChanged(queryClient);
      }
      // That it waits for a restart is said here too, where it is sure
      // to be heard and seen: the notice is at the top of the page.
      toast.success(
        kept.restart_needed && !before?.restart_needed
          ? `${t("settings.saved")}. ${t("settings.restartNeeded")}`
          : t("settings.saved"),
      );
    } catch (failure) {
      // Shown as it stands, which is as it was.
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
    } finally {
      underWay.current = false;
      setSaving(null);
    }
  };

  const restart = async () => {
    if (restarting) return;
    setRestarting(true);
    try {
      await api.restart();
      toast.success(t("settings.restarted"));
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
      setRestarting(false);
      return;
    }
    await untilBack();
  };

  // Until Meepearl is back, and says what it now runs with: left as it was,
  // the notice would ask for another restart. Whether it is.
  const untilBack = async (): Promise<boolean> => {
    let back = false;
    let refusing = false;
    for (
      let tries = 0;
      tries < BACK_WITHIN_TRIES && !back && !refusing;
      tries++
    ) {
      await new Promise((resolve) => setTimeout(resolve, BACK_EVERY_MS));
      try {
        const now = await api.settings();
        queryClient.setQueryData<SettingsResponse>(KEY, now);
        back = true;
      } catch (failure) {
        // An answer, even one that refuses, is Meepearl being back: the
        // session may not have outlasted the restart. No answer: not yet.
        refusing = failure instanceof ApiError && failure.status > 0;
      }
    }
    setRestarting(false);
    if (refusing) {
      // What it refuses with is shown by what fetches the settings, or
      // by the form to sign in.
      queryClient.invalidateQueries({ queryKey: KEY });
    } else if (back) {
      toast.success(t("settings.back"));
      // The button went with the notice it was in.
      setTimeout(() => {
        const nowhere =
          !document.activeElement || document.activeElement === document.body;
        if (nowhere) document.getElementById("content")?.focus();
      });
    } else {
      toast.error(t("settings.notBack"));
    }
    return back;
  };

  const wasRestored = async (answer: Restored) => {
    setRestored(answer);
    if (answer.restarts) {
      setRestarting(true);
      await untilBack();
    }
    // Back or not, nothing that was read before holds, nor what is typed in
    // the tabs it was about: they are drawn anew.
    await queryClient.invalidateQueries();
    queryClient.removeQueries({ type: "inactive" });
    setReplaced((times) => times + 1);
  };

  const heading = (
    <h1 className="mb-4 text-2xl font-semibold">{t("settings.heading")}</h1>
  );

  if (isLoading) {
    return (
      <div className="container pb-6 pt-1 lg:pt-6">
        {heading}
        <div
          role="status"
          className="flex items-center justify-center card py-16"
        >
          <Loader2
            className="h-6 w-6 animate-spin text-signal-ink"
            aria-hidden
          />
          <span className="ml-2 text-sm text-muted-foreground">
            {t("settings.loading")}
          </span>
        </div>
      </div>
    );
  }

  if (saidByThePage(error)) {
    // The screen that is about to replace this page says it.
    return <div className="container pb-6 pt-1 lg:pt-6">{heading}</div>;
  }

  if (error || !data) {
    return (
      <div className="container pb-6 pt-1 lg:pt-6">
        {heading}
        <div
          role="alert"
          className="flex flex-col items-center card px-6 py-12 text-center"
        >
          <TriangleAlert className="h-8 w-8 text-danger" aria-hidden />
          <h2 className="mt-3 text-lg font-semibold">
            {t("settings.loadError")}
          </h2>
          <p className="mt-1 max-w-prose text-sm text-muted-foreground">
            {errorText(error, t, lang)}
          </p>
          <Button
            variant="secondary"
            className="mt-4"
            onClick={() => refetch()}
          >
            {t("files.error.retry")}
          </Button>
        </div>
      </div>
    );
  }

  const box = (setting: Switch, label: TextKey, hint: TextKey) => (
    <div>
      <label className="flex min-h-11 items-center gap-3 font-medium">
        <input
          type="checkbox"
          checked={data.settings[setting]}
          aria-describedby={`${setting}-hint`}
          aria-disabled={saving !== null}
          onChange={(event) => keep({ [setting]: event.target.checked })}
          className="h-5 w-5 shrink-0 accent-signal-ink ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
        />
        {t(label)}
      </label>
      <p
        id={`${setting}-hint`}
        className="pl-8 text-sm leading-relaxed text-muted-foreground"
      >
        {t(hint)}
      </p>
    </div>
  );

  return (
    <div className="container pb-6 pt-1 lg:pt-6">
      {heading}
      <div>
        {data.restart_needed && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-input bg-card p-4.5">
            {/* Not announced from here: the message that says "Saved"
                says it, and this would have it read out twice. */}
            <p className="min-w-[min(100%,14rem)] flex-1 text-base leading-relaxed">
              {t("settings.restartNeeded")}{" "}
              {!data.can_restart && t("settings.restartByHand")}
            </p>
            {data.can_restart && (
              <Button
                className="gap-2"
                aria-disabled={restarting}
                onClick={restart}
              >
                {restarting ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                ) : (
                  <RotateCcw className="h-4 w-4" aria-hidden />
                )}
                {t(restarting ? "settings.restarting" : "settings.restart")}
              </Button>
            )}
          </div>
        )}
      </div>
      <div className="lg:grid lg:grid-cols-[14.375rem_minmax(0,1fr)] lg:gap-4.5">
        <Tabs tab={tab} />
        <div>
          <Panel key={`upkeep-${replaced}`} name="upkeep" tab={tab}>
            <Part under title={t("upkeep.title")}>
              <Upkeep />
            </Part>
          </Panel>
          <Panel key={`printer-${replaced}`} name="printer" tab={tab}>
            <Part title={t("settings.printer")}>
              <form
                className="grid gap-3"
                onSubmit={(event: FormEvent) => {
                  event.preventDefault();
                  keep({ printer_display_name: name });
                }}
              >
                <div className="grid gap-1.5">
                  <label htmlFor="printer-name" className="text-sm font-medium">
                    {t("settings.name")}
                  </label>
                  <input
                    id="printer-name"
                    value={name}
                    maxLength={64}
                    autoComplete="off"
                    aria-describedby="printer-name-hint"
                    onChange={(event) => setName(event.target.value)}
                    className="flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  />
                  <p
                    id="printer-name-hint"
                    className="text-sm leading-relaxed text-muted-foreground"
                  >
                    {t("settings.name.hint")}
                  </p>
                </div>
                <div>
                  <Button
                    type="submit"
                    variant="secondary"
                    aria-disabled={saving !== null}
                  >
                    {t("settings.name.save")}
                  </Button>
                </div>
              </form>
              <PrinterProfile
                current={data.settings.printer_profile}
                saving={saving !== null}
                onUse={(profile) => keep({ printer_profile: profile })}
              />
              {data.printer_link && (
                <PrinterLinkForm link={data.printer_link} />
              )}
            </Part>
            <Part title={t("settings.prints")}>
              {box(
                "adhesion_check",
                "settings.adhesion",
                "settings.adhesion.hint",
              )}
              {data.printer_link?.kind === "serial" &&
                data.settings.stir_before_print !== undefined && (
                  <MinutesOption
                    label={t("settings.stir")}
                    hint={t("settings.stir.hint")}
                    minutes={data.settings.stir_before_print}
                    atFirst={data.settings.stir_before_print || 5}
                    disabled={saving !== null}
                    onChange={(minutes) => keep({ stir_before_print: minutes })}
                  />
                )}
              {data.printer_link?.kind === "serial" &&
                !!data.settings.stir_before_print &&
                data.settings.stir_after_hours !== undefined && (
                  <StirWhen
                    hours={data.settings.stir_after_hours}
                    disabled={saving !== null}
                    onChange={(hours) => keep({ stir_after_hours: hours })}
                  />
                )}
            </Part>
          </Panel>
          <Panel key={`equipment-${replaced}`} name="equipment" tab={tab}>
            <Part title={t("homeAssistant.title")}>
              <HomeAssistant />
            </Part>
            <Part title={t("homekit.title")}>
              <HomeKit />
            </Part>
            <Part title={t("apps.title")}>
              <MobileApps />
            </Part>
            <Part title={t("mqtt.title")}>
              <Mqtt />
            </Part>
            <Part title={t("robots.title")}>
              <RobotSettings />
            </Part>
            <Part title={t("cameras.title")}>
              <Cameras />
            </Part>
          </Panel>
          <Panel key={`resins-${replaced}`} name="resins" tab={tab}>
            <Part under title={t("resins.title")}>
              <Resins />
            </Part>
          </Panel>
          <Panel key={`files-${replaced}`} name="files" tab={tab}>
            <Part title={t("settings.files")}>
              {box(
                "assume_printer_off",
                "settings.assumeOff",
                "settings.assumeOff.hint",
              )}
            </Part>
            <Part title={t("settings.slicers")}>
              <p className="text-base leading-relaxed text-muted-foreground">
                {t("settings.slicers.intro")}
              </p>
              {box(
                "uvtools_enabled",
                "settings.uvtools",
                "settings.uvtools.hint",
              )}
              {box("sdcp_enabled", "settings.sdcp", "settings.sdcp.hint")}
            </Part>
          </Panel>
          <Panel name="access" tab={tab}>
            <Part title={t("settings.password")}>
              <ChangePassword />
              <div className="border-t pt-4">
                <Button
                  variant="secondary"
                  className="gap-2"
                  onClick={() => {
                    signOut().catch((failure) =>
                      toast.error(
                        errorText(failure, t, lang),
                        helpForError(failure),
                      ),
                    );
                  }}
                >
                  <LogOut className="h-4 w-4" aria-hidden />
                  {t("settings.signOut")}
                </Button>
              </div>
            </Part>
            <Part title={t("settings.keys")}>
              <AccessKeys />
            </Part>
            <Part title={t("settings.code")}>
              <OneTimeCode
                onChanged={() =>
                  queryClient.invalidateQueries({ queryKey: ["journal"] })
                }
              />
            </Part>
            <Part title={t("settings.journal")}>
              <SignIns />
            </Part>
          </Panel>
          <Panel name="appearance" tab={tab}>
            <Part under title={t("appearance.open")}>
              <Appearance />
            </Part>
          </Panel>
          <Panel name="computer" tab={tab}>
            <Updates
              around={(shown) => (
                <Part title={t("updates.title")}>{shown}</Part>
              )}
            />
            <Part title={t("power.heading")}>
              <Computer />
            </Part>
            <Part title={t("backup.title")}>
              <Backup
                restored={restored}
                restarting={restarting}
                onRestored={wasRestored}
              />
            </Part>
            <Part id="diagnostics" title={t("settings.diagnostics")}>
              <Diagnostics />
            </Part>
          </Panel>
        </div>{" "}
      </div>
    </div>
  );
}

function ChangePassword() {
  const { t, lang } = useI18n();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  // Kept as it came, and worded when drawn: in the language the page is
  // in by then.
  const [refused, setRefused] = useState<{
    on: "current" | "new" | "again" | "form";
    why: TextKey | { failure: unknown };
    said: number;
  } | null>(null);
  const said = useRef(0);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const fields = {
    current: useRef<HTMLInputElement>(null),
    new: useRef<HTMLInputElement>(null),
    again: useRef<HTMLInputElement>(null),
  };

  const refuse = (
    on: "current" | "new" | "again" | "form",
    why: TextKey | { failure: unknown },
  ) => {
    setRefused({ on, why, said: ++said.current });
    // What is about no field is read from the first one.
    fields[on === "form" ? "current" : on].current?.focus();
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (underWay.current) return;
    if (!current || !next) {
      // Said, rather than a button that seems to do nothing.
      refuse(current ? "new" : "current", "error.password_missing");
      return;
    }
    if (next !== again) {
      refuse("again", "choose.mismatch");
      return;
    }
    underWay.current = true;
    setBusy(true);
    setRefused(null);
    try {
      await api.changePassword(current, next);
      setCurrent("");
      setNext("");
      setAgain("");
      toast.success(t("settings.password.changed"));
    } catch (failure) {
      const aboutTheNew =
        failure instanceof ApiError &&
        (failure.code === "password_too_short" ||
          failure.code === "password_too_long" ||
          failure.code === "password_too_common");
      // The form that replaces the page says it.
      if (saidByThePage(failure)) return;
      const aboutTheCurrent =
        failure instanceof ApiError && failure.code === "wrong_password";
      // Anything else is about no field: none is marked as wrong.
      refuse(aboutTheNew ? "new" : aboutTheCurrent ? "current" : "form", {
        failure,
      });
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const error = (on: "current" | "new" | "again" | "form") =>
    refused?.on !== on ? null : typeof refused.why === "string" ? (
      t(refused.why)
    ) : (
      <ErrorLine error={refused.why.failure} />
    );
  const typed = (set: (value: string) => void) => (value: string) => {
    set(value);
    setRefused(null);
  };

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <PasswordField
        ref={fields.current}
        id="current-password"
        label={t("settings.password.current")}
        describedBy={error("form") ? "change-password-error" : undefined}
        autoComplete="current-password"
        value={current}
        error={error("current")}
        errorSaid={refused?.said}
        onChange={typed(setCurrent)}
      />
      <PasswordField
        ref={fields.new}
        id="new-password"
        label={t("choose.new")}
        hint={t("choose.hint")}
        autoComplete="new-password"
        value={next}
        error={error("new")}
        errorSaid={refused?.said}
        onChange={typed(setNext)}
      />
      <PasswordField
        ref={fields.again}
        id="new-password-again"
        label={t("settings.password.repeat")}
        autoComplete="new-password"
        value={again}
        error={error("again")}
        errorSaid={refused?.said}
        onChange={typed(setAgain)}
      />
      {error("form") && (
        <p
          key={refused?.said}
          id="change-password-error"
          role="alert"
          className="text-sm leading-relaxed text-danger"
        >
          {error("form")}
        </p>
      )}
      <div>
        <Button type="submit" className="gap-2" aria-disabled={busy}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          {t("settings.password.change")}
        </Button>
      </div>
    </form>
  );
}
