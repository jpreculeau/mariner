import { Fragment, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, type Diagnostics as Found } from "@/lib/api";
import {
  answerText,
  firmwareText,
  portText,
  reportFileName,
  reportText,
  roomText,
  seenText,
  voltageText,
} from "@/lib/diagnostics";
import { errorText } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-2">
      <h3 className="text-base font-semibold">{title}</h3>
      {children}
    </section>
  );
}

function Rows({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-4 gap-y-1 text-base sm:grid-cols-[minmax(0,13rem)_minmax(0,1fr)]">
      {rows.map(([label, value]) => (
        <Fragment key={label}>
          <dt className="mt-2 font-medium text-muted-foreground sm:mt-0">
            {label}
          </dt>
          <dd className="[overflow-wrap:anywhere]">{value}</dd>
        </Fragment>
      ))}
    </dl>
  );
}

/**
 * A table wider than the screen scrolls here; a keyboard can reach it, and
 * a reader is told what it holds.
 */
function Scrolling({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:outline-ring"
    >
      {children}
    </div>
  );
}

const th = "py-2 pr-4 font-medium";
const td = "py-2 pr-4 align-top [overflow-wrap:anywhere]";

/**
 * What Mariner knows of the printer and of the computer, and the report
 * to attach to a request for help. Read when the page opens and when asked
 * again, not by itself.
 */
export function Diagnostics() {
  const words = useI18n();
  const { t, lang } = words;
  const { data, error, isError, isFetching, refetch, dataUpdatedAt } = useQuery(
    {
      queryKey: ["diagnostics"],
      queryFn: () => api.diagnostics(),
      staleTime: 0,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    },
  );

  const download = (found: Found) => {
    const now = new Date();
    const url = URL.createObjectURL(
      new Blob([reportText(found, now)], { type: "text/plain;charset=utf-8" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = reportFileName(now);
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url));
  };

  const when = new Intl.DateTimeFormat(lang, {
    dateStyle: "short",
    timeStyle: "medium",
  });
  const moment = (seconds: number) => (
    <time dateTime={new Date(seconds * 1000).toISOString()}>
      {when.format(new Date(seconds * 1000))}
    </time>
  );
  const unknown = t("diagnostics.notKnown");

  return (
    <div className="grid gap-5">
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("diagnostics.intro")}
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="outline"
          className="gap-2"
          aria-disabled={isFetching}
          onClick={() => {
            if (!isFetching) refetch();
          }}
        >
          <RefreshCw className="h-4 w-4" aria-hidden />
          {t("diagnostics.refresh")}
        </Button>
        <Button
          variant="outline"
          className="gap-2"
          aria-disabled={!data}
          aria-describedby="diagnostics-download-hint"
          onClick={() => {
            if (data) download(data);
          }}
        >
          <Download className="h-4 w-4" aria-hidden />
          {t("diagnostics.download")}
        </Button>
        {/* Said to those who cannot see the list change. */}
        <p role="status" className="text-sm text-muted-foreground">
          {isFetching
            ? t("diagnostics.loading")
            : data
              ? t("diagnostics.readAt", {
                  time: new Intl.DateTimeFormat(lang, {
                    timeStyle: "medium",
                  }).format(new Date(dataUpdatedAt)),
                })
              : ""}
        </p>
      </div>
      <p
        id="diagnostics-download-hint"
        className="text-sm leading-relaxed text-muted-foreground"
      >
        {t("diagnostics.download.hint")}
      </p>
      {isError && (
        <p role="alert" className="text-base font-medium text-danger">
          {t("diagnostics.unread")} {errorText(error, t, lang)}
        </p>
      )}
      {data && (
        <>
          <Group title={t("diagnostics.mariner")}>
            <Rows
              rows={[
                [t("diagnostics.version"), data.mariner?.version ?? unknown],
              ]}
            />
          </Group>
          <Group title={t("diagnostics.computer")}>
            <Rows
              rows={[
                [t("diagnostics.model"), data.computer?.model ?? unknown],
                [t("diagnostics.system"), data.computer?.system ?? unknown],
                [t("diagnostics.kernel"), data.computer?.kernel ?? unknown],
                [t("diagnostics.python"), data.computer?.python ?? unknown],
                [
                  t("diagnostics.voltage"),
                  <span
                    key="voltage"
                    className={
                      data.computer?.under_voltage
                        ? "font-medium text-danger"
                        : undefined
                    }
                  >
                    {voltageText(words, data.computer?.under_voltage ?? null)}
                  </span>,
                ],
              ]}
            />
          </Group>
          <Group title={t("diagnostics.printer")}>
            <Rows
              rows={
                data.printer
                  ? [
                      [t("diagnostics.port"), portText(words, data.printer)],
                      [t("diagnostics.seen"), seenText(words, data.printer)],
                      [
                        t("diagnostics.firmware"),
                        firmwareText(words, data.printer),
                      ],
                    ]
                  : [[t("diagnostics.port"), unknown]]
              }
            />
          </Group>
          <Group title={t("diagnostics.room")}>
            <Rows
              rows={[
                [t("diagnostics.room.files"), roomText(words, data.room.files)],
                [t("diagnostics.room.spool"), roomText(words, data.room.spool)],
              ]}
            />
          </Group>
          <Group title={t("diagnostics.exchanges")}>
            {data.exchanges.length === 0 ? (
              <p className="text-base text-muted-foreground">
                {t("diagnostics.none")}
              </p>
            ) : (
              <Scrolling label={t("diagnostics.exchanges")}>
                <table
                  aria-label={t("diagnostics.exchanges")}
                  className="w-full border-collapse text-left text-sm"
                >
                  <thead>
                    <tr className="border-b">
                      <th scope="col" className={th}>
                        {t("diagnostics.exchanges.when")}
                      </th>
                      <th scope="col" className={th}>
                        {t("diagnostics.exchanges.command")}
                      </th>
                      <th scope="col" className={th}>
                        {t("diagnostics.exchanges.answer")}
                      </th>
                      <th scope="col" className="py-2 font-medium">
                        {t("diagnostics.exchanges.took")}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.exchanges.map((each, index) => (
                      <tr key={`${each.at}-${index}`} className="border-b">
                        <td className={td}>{moment(each.at)}</td>
                        <td className={`${td} font-mono`}>{each.command}</td>
                        <td className={`${td} font-mono`}>
                          {answerText(words, each)}
                        </td>
                        <td className="py-2 align-top">
                          {t("diagnostics.ms", { ms: each.ms })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Scrolling>
            )}
          </Group>
          <Group title={t("diagnostics.problems")}>
            {data.problems.length === 0 ? (
              <p className="text-base text-muted-foreground">
                {t("diagnostics.none")}
              </p>
            ) : (
              <>
                <p className="text-base text-muted-foreground">
                  {t("diagnostics.problems.total", {
                    count: data.problems_since_start,
                  })}
                </p>
                <Scrolling label={t("diagnostics.problems")}>
                  <table
                    aria-label={t("diagnostics.problems")}
                    className="w-full border-collapse text-left text-sm"
                  >
                    <thead>
                      <tr className="border-b">
                        <th scope="col" className={th}>
                          {t("diagnostics.problems.when")}
                        </th>
                        <th scope="col" className={th}>
                          {t("diagnostics.problems.level")}
                        </th>
                        <th scope="col" className={th}>
                          {t("diagnostics.problems.where")}
                        </th>
                        <th scope="col" className={th}>
                          {t("diagnostics.problems.what")}
                        </th>
                        <th scope="col" className="py-2 font-medium">
                          {t("diagnostics.problems.error")}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.problems.map((each, index) => (
                        <tr key={`${each.at}-${index}`} className="border-b">
                          <td className={td}>{moment(each.at)}</td>
                          <td className={td}>{each.level}</td>
                          <td className={`${td} font-mono`}>{each.where}</td>
                          <td className={td}>{each.what}</td>
                          <td className="py-2 align-top font-mono [overflow-wrap:anywhere]">
                            {each.error ?? ""}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Scrolling>
              </>
            )}
          </Group>
        </>
      )}
    </div>
  );
}
