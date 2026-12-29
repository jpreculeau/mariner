import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download, ExternalLink, Plus } from "lucide-react";
import { Link } from "react-router";
import { StandIn } from "@/components/StandIn";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { usePageTitle } from "@/hooks/use-page-title";
import { usePrintStatus } from "@/hooks/use-print-status";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { isSupportedKind } from "@/lib/kinds";
import {
  METHOD,
  ROOK,
  slicedRookFor,
  slicedRooks,
  testPieces,
  type SlicedRook,
} from "@/lib/test-pieces";
import { useUploads } from "@/lib/uploads";

const STEPS = [
  "testPieces.step.get",
  "testPieces.step.slice",
  "testPieces.step.send",
] as const;

/** The rook sliced for this printer, put among the files in one press. */
function Sliced({ rook }: { rook: SlicedRook }) {
  const { t, lang } = useI18n();
  const uploads = useUploads();
  const [fetching, setFetching] = useState(false);
  const busy = fetching || uploads.busy;
  const add = async () => {
    setFetching(true);
    try {
      const answer = await fetch(rook.file);
      // For a file that is not there, Meepearl answers with its own page.
      const page = answer.headers.get("Content-Type")?.startsWith("text/html");
      if (!answer.ok || page) throw new Error(String(answer.status));
      const name = rook.file.slice(rook.file.lastIndexOf("/") + 1);
      uploads.enqueue([new File([await answer.arrayBuffer()], name)], ".");
    } catch {
      toast.error(t("testPieces.sliced.failed"));
    } finally {
      setFetching(false);
    }
  };
  const seconds = (count: number) => count.toLocaleString(lang);
  return (
    <>
      <Button aria-disabled={busy} onClick={() => !busy && add()}>
        <Plus aria-hidden />
        {t("testPieces.sliced.add")}
      </Button>
      <p className="max-w-prose leading-relaxed">
        {t("testPieces.sliced.what", {
          printer: rook.printer,
          exposure: seconds(rook.exposure),
          bottom: seconds(rook.bottom),
        })}
      </p>
    </>
  );
}

/** Objects to print to see that a resin is well set. */
const TestPieces = () => {
  const { t } = useI18n();
  usePageTitle(t("testPieces.heading"));
  const { data } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings(),
  });
  const rook = slicedRookFor(data?.settings.printer_profile);
  const onlyWatched = usePrintStatus(false).data?.only_watched;
  const sliced = !onlyWatched && rook && isSupportedKind(rook.file) && rook;
  return (
    <div className="container grid gap-5 pb-6 pt-1 lg:pt-6">
      <div>
        <Button asChild variant="link" className="-ml-1 h-auto px-1">
          <Link to="/files">
            <ArrowLeft aria-hidden />
            {t("testPieces.back")}
          </Link>
        </Button>
        <h1 className="text-2xl font-semibold">{t("testPieces.heading")}</h1>
        <p className="mt-2 max-w-prose text-base leading-relaxed text-muted-foreground">
          {t("testPieces.intro")}
        </p>
      </div>

      <section aria-labelledby="test-rook" className="card p-4.5">
        <div className="flex flex-wrap items-start gap-5">
          <StandIn which="tower" reached={1} className="w-24 shrink-0" />
          <div className="grid min-w-0 flex-1 basis-64 justify-items-start gap-3">
            <h2 id="test-rook" className="text-lg font-semibold">
              {t("testPieces.rook")}
            </h2>
            <p className="max-w-prose leading-relaxed">
              {t("testPieces.rook.what")}
            </p>
            {sliced && <Sliced rook={sliced} />}
            <Button asChild variant={sliced ? "secondary" : "default"}>
              <a href={ROOK.file} download>
                <Download aria-hidden />
                {t("testPieces.rook.get")}
              </a>
            </Button>
            <p className="max-w-prose text-sm leading-relaxed text-muted-foreground">
              {t("testPieces.rook.by")}{" "}
              {(["first", "makes", "licence"] as const).map((one, index) => (
                <Fragment key={one}>
                  {index > 0 && " · "}
                  <a
                    href={ROOK[one]}
                    target="_blank"
                    rel="noreferrer"
                    className="underline underline-offset-4"
                  >
                    {t(`testPieces.rook.${one}`)}
                  </a>
                </Fragment>
              ))}
            </p>
          </div>
        </div>
        <h3 className="mt-4 font-semibold">{t("testPieces.slice")}</h3>
        <ol className="mt-2 grid max-w-prose list-decimal gap-1.5 pl-6 leading-relaxed">
          {STEPS.map((step) => (
            <li key={step}>{t(step)}</li>
          ))}
        </ol>
        <details className="mt-3">
          <summary className="min-h-11 cursor-pointer py-2.5 font-semibold">
            {t("testPieces.sliced.all")}
          </summary>
          <p className="max-w-prose leading-relaxed text-muted-foreground">
            {t("testPieces.sliced.all.what")}
          </p>
          <ul className="mt-1 flex flex-wrap gap-x-5">
            {slicedRooks.map(({ printer, file }) => (
              <li key={file}>
                <a
                  href={file}
                  download
                  className="inline-flex min-h-11 items-center gap-2 underline underline-offset-4"
                >
                  <Download className="h-4 w-4 shrink-0" aria-hidden />
                  {printer}
                </a>
              </li>
            ))}
          </ul>
        </details>
      </section>

      <section aria-labelledby="test-others" className="card p-4.5">
        <h2 id="test-others" className="text-lg font-semibold">
          {t("testPieces.others")}
        </h2>
        <p className="mt-2 max-w-prose leading-relaxed text-muted-foreground">
          {t("testPieces.others.what")}
        </p>
        <ul className="mt-3 divide-y">
          {testPieces.map(({ name, maker, checks, site }) => (
            <li key={site} className="py-3">
              <a
                href={site}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-11 items-center gap-2 font-semibold underline underline-offset-4 [overflow-wrap:anywhere]"
              >
                {name}
                <ExternalLink className="h-4 w-4 shrink-0" aria-hidden />
              </a>
              <p className="text-sm text-muted-foreground">{maker}</p>
              <p className="mt-1 max-w-prose leading-relaxed">{t(checks)}</p>
            </li>
          ))}
        </ul>
        <a
          href={METHOD}
          target="_blank"
          rel="noreferrer"
          className="mt-3 inline-flex min-h-11 items-center gap-2 underline underline-offset-4"
        >
          {t("testPieces.method")}
          <ExternalLink className="h-4 w-4 shrink-0" aria-hidden />
        </a>
      </section>
    </div>
  );
};

export default TestPieces;
