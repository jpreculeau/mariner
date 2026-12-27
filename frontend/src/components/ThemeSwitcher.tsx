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
          className="flex h-8 w-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          aria-label={t("appearance.open")}
        >
          <Palette className="h-4 w-4" aria-hidden />
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        aria-label={t("appearance.open")}
        className="w-64 p-2"
      >
        <Appearance />
      </PopoverContent>
    </Popover>
  );
}
