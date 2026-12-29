import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { ErrorLine } from "@/components/WhatToDo";
import { Button } from "@/components/ui/button";
import { ROBOTS } from "@/hooks/use-robots";
import { useAccess } from "@/lib/access";
import {
  api,
  ApiError,
  type Robot,
  type RobotSettings as Settings,
  type RobotToKeep,
} from "@/lib/api";
import { saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { FIELD } from "@/lib/printerModels";

const KEY = ["robots", "settings"];
const AT_MOST = 6;
const MINUTES = [1, 2, 5, 10, 20, 30, 60];
const AFTER = [1, 5, 10, 15, 30, 60, 120, 240];
const NEW: Robot = {
  id: "",
  name: "",
  target: "",
  key_set: false,
  minutes: 5,
  after: null,
};

/** As they are kept: a key is never told, null leaves it as it is. */
const asKept = ({ key_set: _, ...robot }: Robot): RobotToKeep => ({
  ...robot,
  key: null,
});

/** The robots that can be asked for something, from the local network alone. */
export function RobotSettings() {
  const { t } = useI18n();
  const { fromInternet } = useAccess();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.robotSettings(),
    enabled: !fromInternet,
    staleTime: 0,
  });
  if (fromInternet)
    return <p className="text-base leading-relaxed">{t("robots.localOnly")}</p>;
  if (data) return <Kept settings={data} />;
  if (!error || saidByThePage(error)) return null;
  return (
    <div className="grid justify-items-start gap-3">
      <p role="alert" className="text-base text-danger">
        <ErrorLine error={error} />
      </p>
      <Button variant="secondary" onClick={() => refetch()}>
        {t("files.error.retry")}
      </Button>
    </div>
  );
}

function Kept({ settings }: { settings: Settings }) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const { robots } = settings;
  // With those there were then: what another page changes since is not undone.
  const [open, setOpen] = useState<{ robot: Robot; among: Robot[] } | null>(
    null,
  );
  const [failure, setFailure] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  // What was pressed goes: what is left has focus.
  const place = useRef<HTMLParagraphElement>(null);
  const [goesThere, setGoesThere] = useState(0);
  useEffect(() => {
    if (goesThere) place.current?.focus();
  }, [goesThere]);

  const keep = async (list: RobotToKeep[], insteadOf: Robot[]) => {
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setFailure(null);
    try {
      const kept = await api.saveRobots(list, insteadOf);
      queryClient.setQueryData<Settings>(KEY, kept);
      queryClient.invalidateQueries({ queryKey: ROBOTS, exact: true });
      setOpen(null);
      setGoesThere((times) => times + 1);
    } catch (wrong) {
      if (!saidByThePage(wrong)) setFailure(wrong);
      if (wrong instanceof ApiError && wrong.code === "robots_changed") {
        // To be there when it is tried again.
        await queryClient.invalidateQueries({ queryKey: KEY });
        const now = queryClient.getQueryData<Settings>(KEY)?.robots;
        setOpen((form) => form && { ...form, among: now ?? form.among });
      }
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };
  const close = () => {
    setOpen(null);
    setFailure(null);
    setGoesThere((times) => times + 1);
  };

  return (
    <div className="grid gap-4">
      <p
        ref={place}
        tabIndex={-1}
        className="rounded-sm text-base leading-relaxed text-muted-foreground focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {t("robots.intro")}
      </p>
      {!open && robots.length > 0 && (
        <ul className="grid gap-3">
          {robots.map((robot) => (
            <li key={robot.id} className="grid gap-2 rounded-lg border p-4">
              <p className="break-words font-semibold">{robot.name}</p>
              <p className="break-all text-sm text-muted-foreground">
                {robot.target}
              </p>
              <div className="buttons gap-3">
                <Button
                  variant="secondary"
                  aria-label={t("robots.change.which", { name: robot.name })}
                  aria-disabled={busy}
                  onClick={() => !busy && setOpen({ robot, among: robots })}
                >
                  {t("robots.change")}
                </Button>
                <Button
                  variant="danger"
                  aria-label={t("robots.remove.which", { name: robot.name })}
                  aria-disabled={busy}
                  onClick={() =>
                    keep(
                      robots.filter((one) => one !== robot).map(asKept),
                      robots,
                    )
                  }
                >
                  {t("robots.remove")}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {open ? (
        <Form
          robot={open.robot}
          keyOf={open.among.find(
            (one) => one.id === open.robot.id && one.key_set,
          )}
          linked={settings.home_assistant}
          followed={settings.prints_followed}
          busy={busy}
          onCancel={close}
          onSave={(robot) =>
            keep(
              [
                ...open.among.map((one) =>
                  one.id === robot.id ? robot : asKept(one),
                ),
                // Taken away meanwhile, perhaps, from another page.
                ...(open.among.some((one) => one.id === robot.id)
                  ? []
                  : [robot]),
              ],
              open.among,
            )
          }
        />
      ) : (
        robots.length < AT_MOST && (
          <div>
            <Button
              variant="secondary"
              aria-disabled={busy}
              onClick={() => !busy && setOpen({ robot: NEW, among: robots })}
            >
              {t("robots.add")}
            </Button>
          </div>
        )
      )}
      <p role="alert" className="text-base text-danger empty:absolute">
        {failure !== null && <ErrorLine error={failure} />}
      </p>
    </div>
  );
}

function Form({
  robot,
  keyOf,
  linked,
  followed,
  busy,
  onSave,
  onCancel,
}: {
  robot: Robot;
  /** The same, as it is kept by now, if a key is. */
  keyOf: Robot | undefined;
  /** Whether Home Assistant is, for a script of its own. */
  linked: boolean;
  /** Whether prints are, for one asked after them. */
  followed: boolean;
  busy: boolean;
  onSave: (robot: RobotToKeep) => void;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  const id = useId();
  const [name, setName] = useState(robot.name);
  const [target, setTarget] = useState(robot.target);
  const [key, setKey] = useState("");
  const [minutes, setMinutes] = useState(robot.minutes);
  const [after, setAfter] = useState(robot.after);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => first.current?.focus(), []);

  const isScript = target.trim().startsWith("script.");
  const isSame = target.trim() === keyOf?.target;
  const save = (event: FormEvent) => {
    event.preventDefault();
    onSave({
      id: robot.id,
      name,
      target: target.trim(),
      // Of no use to a script, and never sent to another address.
      key: isScript ? "" : key || (isSame ? null : ""),
      minutes,
      after,
    });
  };
  const count = (number: number) =>
    t(number === 1 ? "plate.minute" : "plate.count", { count: number });
  // One that was set up otherwise than here is shown as it is.
  const among = (list: number[], one: number | null) =>
    one === null || list.includes(one)
      ? list
      : [...list, one].sort((a, b) => a - b);

  return (
    <form noValidate onSubmit={save} className="grid gap-4">
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-name`} className="text-sm font-medium">
          {t("robots.name")}
        </label>
        <input
          ref={first}
          id={`${id}-name`}
          value={name}
          maxLength={40}
          autoComplete="off"
          readOnly={busy}
          aria-describedby={`${id}-name-hint`}
          onChange={(event) => setName(event.target.value)}
          className={FIELD}
        />
        <p id={`${id}-name-hint`} className="text-sm text-muted-foreground">
          {t("robots.name.hint")}
        </p>
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-target`} className="text-sm font-medium">
          {t("robots.target")}
        </label>
        <input
          id={`${id}-target`}
          value={target}
          maxLength={200}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          readOnly={busy}
          aria-describedby={`${id}-target-hint`}
          onChange={(event) => setTarget(event.target.value)}
          className={FIELD}
        />
        <p id={`${id}-target-hint`} className="text-sm text-muted-foreground">
          {t(
            isScript && !linked
              ? "robots.target.notLinked"
              : "robots.target.hint",
          )}
        </p>
      </div>
      {!isScript && (
        <div className="grid gap-1.5">
          <label htmlFor={`${id}-key`} className="text-sm font-medium">
            {t("robots.key")}
          </label>
          <input
            id={`${id}-key`}
            type="password"
            value={key}
            maxLength={1000}
            // Not a password of this page's: a browser is not to fill one in.
            autoComplete="new-password"
            readOnly={busy}
            aria-describedby={`${id}-key-hint`}
            onChange={(event) => setKey(event.target.value)}
            className={FIELD}
          />
          <p id={`${id}-key-hint`} className="text-sm text-muted-foreground">
            {t(
              keyOf
                ? isSame
                  ? "robots.key.kept"
                  : "robots.key.again"
                : "robots.key.hint",
            )}
          </p>
        </div>
      )}
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-minutes`} className="text-sm font-medium">
          {t("robots.minutes")}
        </label>
        <select
          id={`${id}-minutes`}
          value={minutes}
          onChange={(event) => setMinutes(Number(event.target.value))}
          className={`${FIELD} w-auto`}
        >
          {among(MINUTES, minutes).map((number) => (
            <option key={number} value={number}>
              {count(number)}
            </option>
          ))}
        </select>
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-after`} className="text-sm font-medium">
          {t("robots.after")}
        </label>
        <select
          id={`${id}-after`}
          value={after ?? ""}
          aria-describedby={`${id}-after-hint`}
          onChange={({ target: { value } }) =>
            setAfter(value ? Number(value) : null)
          }
          className={`${FIELD} w-auto`}
        >
          <option value="">{t("robots.after.never")}</option>
          {among(AFTER, after).map((number) => (
            <option key={number} value={number}>
              {t("robots.after.count", { time: count(number) })}
            </option>
          ))}
        </select>
        <p id={`${id}-after-hint`} className="text-sm text-muted-foreground">
          {t("robots.after.hint")}
        </p>
        <p role="status" className="text-sm empty:absolute">
          {!followed && after !== null && t("robots.notFollowed")}
        </p>
      </div>
      <div className="buttons gap-3">
        <Button type="submit" className="gap-2" aria-disabled={busy}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          {t("robots.save")}
        </Button>
        <Button
          type="button"
          variant="secondary"
          aria-disabled={busy}
          onClick={() => !busy && onCancel()}
        >
          {t("robots.cancel")}
        </Button>
      </div>
    </form>
  );
}
