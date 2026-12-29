import { useId, useState, useSyncExternalStore, type ReactNode } from "react";
import { Check } from "lucide-react";
import {
  chooseTheme,
  followTheme,
  themeInUse,
  themes,
  type PrinterTheme,
} from "@/lib/themes";
import { fonts, getStoredFontId, chooseFont } from "@/lib/fonts";
import { chooseGround, groundChosen, grounds } from "@/lib/ground";
import { languages, useI18n, type TextKey } from "@/lib/i18n";
import {
  chooseStandIn,
  followStandIn,
  standInChosen,
  standIns,
} from "@/lib/stand-in";
import { StandIn } from "@/components/StandIn";
import { cn } from "@/lib/utils";

/** A set of choices of which one is made, under its heading. */
function Choices({
  heading,
  children,
}: {
  heading: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <div role="group" aria-labelledby={id} className="mt-5 first:mt-0">
      <p
        id={id}
        className="mb-2 px-4 text-sm font-medium text-muted-foreground"
      >
        {heading}
      </p>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

/** One choice. The one made is marked: not told by a shade alone. */
function Choice({
  chosen,
  onChoose,
  children,
  className,
  ...rest
}: {
  chosen: boolean;
  onChoose: () => void;
  children: ReactNode;
} & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onClick">) {
  return (
    <button
      onClick={onChoose}
      aria-pressed={chosen}
      className={cn(
        "flex w-full items-center gap-3 min-h-11 rounded-md border-2 border-transparent px-4 py-2 text-left text-base transition-colors",
        chosen
          ? "chosen font-semibold"
          : "text-muted-foreground hover:bg-muted/50 hover:text-foreground",
        className,
      )}
      {...rest}
    >
      <span className="flex min-w-0 flex-1 items-center gap-3">{children}</span>
      {chosen && <Check className="h-5 w-5 shrink-0" aria-hidden data-chosen />}
    </button>
  );
}

/** What a theme looks like, in a dot: its commands, then what is on. */
function sampleOf({ id, colour, on, signal }: PrinterTheme): string {
  if (id === "rainbow") {
    return "linear-gradient(#ff8f8f, #ffb866, #ffe873, #7fdc9b, #86b8ff, #cba2f5)";
  }
  const other = id === "contrast" ? on.dark : (signal ?? colour).dark;
  return `linear-gradient(90deg, ${colour.dark} 50%, ${other} 50%)`;
}

/** The colours of the page, its letters and its language. */
export function Appearance() {
  // It may change without being chosen here: with the printer.
  const theme = useSyncExternalStore(followTheme, themeInUse);
  const [fontId, setFontId] = useState(getStoredFontId);
  const { t, lang, setLang } = useI18n();
  // Told with the theme, whose colours go with it.
  const ground = useSyncExternalStore(followTheme, groundChosen);
  const standIn = useSyncExternalStore(followStandIn, standInChosen);

  return (
    <div>
      <Choices heading={t("appearance.ground")}>
        {grounds.map((one) => (
          <Choice
            key={one}
            chosen={one === ground}
            onChoose={() => chooseGround(one)}
          >
            {t(`appearance.ground.${one}`)}
          </Choice>
        ))}
      </Choices>
      {(["colours", "brands"] as const).map((group) => (
        <Choices key={group} heading={t(`appearance.${group}`)}>
          {themes
            .filter(({ brand }) => !brand === (group === "colours"))
            .map((one) => (
              <Choice
                key={one.id}
                chosen={one.id === theme.id}
                onChoose={() => chooseTheme(one.id)}
              >
                <span
                  className="h-4 w-4 shrink-0 rounded-full border border-input"
                  style={{ background: sampleOf(one) }}
                  aria-hidden
                />
                {one.brand ?? t(`appearance.theme.${one.id}` as TextKey)}
              </Choice>
            ))}
          {group === "brands" && (
            <p className="px-4 pt-1 text-sm leading-relaxed text-muted-foreground">
              {t("appearance.brands.hint")}
            </p>
          )}
        </Choices>
      ))}
      <Choices heading={t("appearance.standIn")}>
        {standIns.map((one) => (
          <Choice
            key={one}
            chosen={one === standIn}
            onChoose={() => chooseStandIn(one)}
          >
            <StandIn which={one} reached={1} small className="h-8 shrink-0" />
            {t(`appearance.standIn.${one}`)}
          </Choice>
        ))}
      </Choices>
      <Choices heading={t("appearance.typeface")}>
        {fonts.map((font) => (
          <Choice
            key={font.id}
            chosen={fontId === font.id}
            onChoose={() => {
              chooseFont(font.id);
              setFontId(font.id);
            }}
            // Shown in its own letters, whichever is in use.
            style={{ fontFamily: font.body }}
          >
            <span className="flex min-w-0 flex-col [overflow-wrap:anywhere]">
              {font.name}
              <span
                className={cn(
                  "text-sm font-normal leading-relaxed",
                  fontId !== font.id && "text-muted-foreground",
                )}
              >
                {t(`font.${font.id}.hint` as TextKey)}
              </span>
            </span>
          </Choice>
        ))}
      </Choices>
      <Choices heading={t("appearance.language")}>
        {languages.map((language) => (
          <Choice
            key={language.id}
            chosen={lang === language.id}
            onChoose={() => setLang(language.id)}
            // Each under its own name, read aloud in its own voice.
            lang={language.id}
          >
            {language.name}
          </Choice>
        ))}
      </Choices>
    </div>
  );
}
