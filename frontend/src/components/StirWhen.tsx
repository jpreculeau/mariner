import { useId, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { FIELD } from "@/lib/printerModels";

const HOURS = [4, 8, 12, 24, 48, 72, 168];
const SUGGESTED = 12;

/** Before which prints the resin is stirred: each one, or only once it has
 * stood for so many hours; 0 for each one. */
export function StirWhen({
  hours,
  disabled,
  onChange,
}: {
  hours: number;
  disabled?: boolean;
  onChange: (hours: number) => void;
}) {
  const { t } = useI18n();
  const field = useId();
  // Chosen again, it is for as long as it was.
  const [last, setLast] = useState(hours || SUGGESTED);
  const choose = (count: number) => {
    if (disabled) return;
    if (count > 0) setLast(count);
    onChange(count);
  };
  // A length that was set in the configuration file may be another one.
  const offered = [...new Set([...HOURS, hours || last])].sort(
    (one, other) => one - other,
  );
  return (
    <fieldset className="grid gap-3 pl-8">
      <legend className="mb-2 font-medium">{t("settings.stir.when")}</legend>
      {([false, true] as const).map((rests) => (
        <div key={String(rests)}>
          <label className="flex items-start gap-3">
            <input
              type="radio"
              name={`${field}-when`}
              checked={hours > 0 === rests}
              aria-describedby={rests ? `${field}-said` : undefined}
              aria-disabled={disabled}
              onChange={() => choose(rests ? last : 0)}
              className="mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
            />
            <span className="min-w-0">
              {t(rests ? "settings.stir.rested" : "settings.stir.each")}
            </span>
          </label>
          {rests && (
            <p
              id={`${field}-said`}
              className="pl-8 text-sm text-muted-foreground"
            >
              {t("settings.stir.rested.hint")}
            </p>
          )}
        </div>
      ))}
      {hours > 0 && (
        <div className="flex flex-wrap items-center gap-3 pl-8">
          <label htmlFor={field}>{t("settings.stir.hours")}</label>
          <select
            id={field}
            value={hours}
            aria-disabled={disabled}
            onChange={(event) => choose(Number(event.target.value))}
            className={`${FIELD} w-auto`}
          >
            {offered.map((count) => (
              <option key={count} value={count}>
                {t(count === 1 ? "settings.stir.hour" : "settings.stir.count", {
                  count,
                })}
              </option>
            ))}
          </select>
        </div>
      )}
    </fieldset>
  );
}
