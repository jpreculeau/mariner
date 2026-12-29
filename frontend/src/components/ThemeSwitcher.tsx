import { Palette } from "lucide-react";
import { Appearance } from "@/components/Appearance";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { useI18n } from "@/lib/i18n";

/** The same as in the settings, for who is not signed in yet. */
export function ThemeSwitcher() {
  const { t } = useI18n();
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          className="flex h-11 w-11 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          aria-label={t("appearance.open")}
        >
          <Palette className="h-5 w-5" aria-hidden />
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        aria-label={t("appearance.open")}
        className="w-72 p-3"
      >
        <Appearance />
      </PopoverContent>
    </Popover>
  );
}
