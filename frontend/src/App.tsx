import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Help } from "@/components/Help";
import { AppNav } from "@/components/AppNav";
import { AppRequests } from "@/components/AppRequests";
import { UploadProvider } from "@/components/UploadProvider";
import { UploadStatus } from "@/components/UploadStatus";
import { LanguageProvider, useI18n } from "@/lib/i18n";
import { api, shouldRetry } from "@/lib/api";
import { themeForPrinter } from "@/lib/themes";
import Index from "./pages/Index";
import Files from "./pages/Files";
import History from "./pages/History";
import NotFound from "./pages/NotFound";
import Settings from "./pages/Settings";
import TestPieces from "./pages/TestPieces";
import { AccessProvider } from "@/components/AccessProvider";
import { Gate } from "@/components/Gate";

/**
 * Put focus in the content when another page is shown: it would
 * otherwise stay on the link that was followed, or fall to the top of
 * the page with the button that was pressed.
 */
function useFocusOnNavigation() {
  // The tabs of the settings are one page: focus stays on the tab.
  const { pathname } = useLocation();
  const page = pathname.startsWith("/settings") ? "/settings" : pathname;
  const shown = useRef(page);
  useEffect(() => {
    if (shown.current === page) return;
    shown.current = page;
    document.getElementById("content")?.focus();
  }, [page]);
}

/**
 * A file dropped on a page that is no drop zone would be opened by the
 * browser in place of the page, and whatever is being sent lost: it is
 * left where it was. Only a drag that carries files is held back, so a
 * text dragged into a field still works; a drop zone still gets its drop.
 */
function useKeepThePage() {
  useEffect(() => {
    const keep = (event: DragEvent) => {
      if (Array.from(event.dataTransfer?.types ?? []).includes("Files")) {
        event.preventDefault();
      }
    };
    window.addEventListener("dragover", keep);
    window.addEventListener("drop", keep);
    return () => {
      window.removeEventListener("dragover", keep);
      window.removeEventListener("drop", keep);
    };
  }, []);
}

/** The page takes the colours of the printer, once it is known. */
function useColoursOfThePrinter() {
  const { data } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings(),
  });
  const printer = data?.settings.printer_profile;
  useEffect(() => {
    if (printer !== undefined) themeForPrinter(printer);
  }, [printer]);
}

function Page() {
  const { t } = useI18n();
  useColoursOfThePrinter();
  useFocusOnNavigation();
  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* First of the page: lets a keyboard go past the menu. Shown only
          when it is reached. */}
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-5 focus:py-3 focus:text-base focus:font-medium focus:text-primary-foreground"
      >
        {t("app.skipToContent")}
      </a>
      <AppNav />
      <AppRequests />
      <UploadStatus />
      <main
        id="content"
        tabIndex={-1}
        className="pb-28 focus:outline-none lg:pb-6"
      >
        <Routes>
          <Route path="/" element={<Index />} />
          <Route path="/files" element={<Files />} />
          <Route path="/files/test-pieces" element={<TestPieces />} />
          <Route path="/history" element={<History />} />
          <Route path="/settings/:tab?" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
    </div>
  );
}

const App = () => {
  // For whatever is shown, the form to sign in as well.
  useKeepThePage();
  // One per page shown, not one for the module: what it has fetched
  // belongs to that page.
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: shouldRetry } },
      }),
  );
  return (
    <QueryClientProvider client={queryClient}>
      <LanguageProvider>
        <BrowserRouter>
          <TooltipProvider>
            <Sonner duration={8000} />
            <AccessProvider>
              {/* Nothing of the printer is drawn, or asked for, before
                the page is signed in. */}
              <Gate>
                <UploadProvider>
                  <Page />
                </UploadProvider>
              </Gate>
              {/* Over the form to sign in as well: it can be read there. */}
              <Help />
            </AccessProvider>
          </TooltipProvider>
        </BrowserRouter>
      </LanguageProvider>
    </QueryClientProvider>
  );
};

export default App;
