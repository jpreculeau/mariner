import { useState, useRef, useEffect, useMemo, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { OnlyWatched } from "@/components/OnlyWatched";
import { usePrintStatus } from "@/hooks/use-print-status";
import { api, ApiError, type FileEntry, type DirectoryEntry } from "@/lib/api";
import { Link, useSearchParams } from "react-router";
import { FileDetailDialog } from "@/components/FileDetailDialog";
import { More } from "@/components/More";
import { MoveDialog } from "@/components/MoveDialog";
import { PrintedFiles } from "@/components/PrintedFiles";
import { Thumbnail } from "@/components/Thumbnail";
import { TidyDialog } from "@/components/TidyDialog";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "@/components/ui/sonner";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import {
  SORT_OPTIONS,
  loadPreferences,
  savePreferences,
  sortFileList,
  type FileListPreferences,
} from "@/lib/fileSort";
import { useI18n } from "@/lib/i18n";
import { mostPrinted, PRINTED_FILES, TIDYING } from "@/lib/prints";
import { useUploads } from "@/lib/uploads";
import { usePageTitle } from "@/hooks/use-page-title";
import { useFocusWithin } from "@/hooks/use-focus-within";
import {
  Blocks,
  Eraser,
  Folder,
  FileText,
  Clock,
  Upload,
  Loader2,
  CornerLeftUp,
  FolderPlus,
  Pencil,
  TriangleAlert,
} from "lucide-react";

/** Which files are shown: those of a folder, or those printed before. */
const VIEWS = ["all", "recent", "frequent"] as const;

/** Compared so: neither the case nor the accents of a name count. */
const plain = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Mn}/gu, "")
    .toLowerCase();

const isWanted = (name: string, wanted: string) =>
  plain(name).includes(plain(wanted.trim()));

export default function Files() {
  const [currentPath, setCurrentPath] = useState(".");
  const [selectedFile, setSelectedFile] = useState<FileEntry | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [newFolderOpen, setNewFolderOpen] = useState(false);
  const [tidying, setTidying] = useState(false);
  const [movingFolder, setMovingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  // Why the folder asked for could not be made, until the name changes.
  const [folderError, setFolderError] = useState<ReactNode>(null);
  // Uploads live above the pages: one goes on when another page is shown.
  const uploads = useUploads();
  const { t, lang, duration, fileSize, date } = useI18n();
  // How the list is sorted and filtered; kept for the next visit.
  const [preferences, setPreferences] =
    useState<FileListPreferences>(loadPreferences);
  const changePreferences = (changes: Partial<FileListPreferences>) => {
    const next = { ...preferences, ...changes };
    setPreferences(next);
    savePreferences(next);
  };
  // Files being dragged over the list. Moving over what is inside it
  // sends a leave and an enter each time: the depth tells when the drag
  // has really left.
  const [dragging, setDragging] = useState(false);
  const dragDepth = useRef(0);
  usePageTitle(t("title.files"));
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const onlyWatched = usePrintStatus(false).data?.only_watched;

  const [address, setAddress] = useSearchParams();
  const view = VIEWS.find((one) => one === address.get("show")) ?? "all";
  // Part of a name, by which what is shown is narrowed.
  const [wanted, setWanted] = useState("");

  const folder = useQuery({
    queryKey: ["files", currentPath],
    queryFn: () => api.listFiles(currentPath),
    enabled: view === "all",
    // A file can be put there by another way than this page.
    refetchInterval: 10_000,
  });
  const printed = useQuery({
    queryKey: PRINTED_FILES,
    queryFn: () => api.printedFiles(),
    enabled: view !== "all",
  });
  // Goes stale with the lists. Where it fails, the list says what is wrong.
  const isRoomShort = useQuery({
    queryKey: TIDYING,
    queryFn: () => api.tidying(),
  }).data?.is_short;
  const data = folder.data;
  const { isLoading, error, refetch } = view === "all" ? folder : printed;

  const createFolderMutation = useMutation({
    mutationFn: (name: string) => api.createDirectory(currentPath, name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files", currentPath] });
      toast.success(t("files.newFolder.created"));
      setNewFolderOpen(false);
      setNewFolderName("");
    },
    onError: (err: Error) => {
      // By the field it is about, where it is read and stays; and back
      // to that field, to change the name.
      setFolderError(<ErrorLine error={err} />);
      document.getElementById("new-folder-name")?.focus();
    },
  });

  useEffect(() => {
    if (!newFolderOpen) setNewFolderName("");
    setFolderError(null);
  }, [newFolderOpen]);

  // When what is shown changes (another folder, an error, a new try) and
  // focus was on something that went with it, put focus on the list
  // rather than let it fall to the top of the page. Not when focus was
  // not in the page: nothing was lost.
  const listRef = useRef<HTMLDivElement>(null);
  const focus = useFocusWithin();
  useEffect(() => {
    if (focus.lost()) listRef.current?.focus();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, printed.data, error, isLoading, isRoomShort]);

  const handleDirectoryClick = (dirname: string) => {
    // It was for what the folder before holds.
    setWanted("");
    if (dirname === "..") {
      setCurrentPath((prev) => {
        const parts = prev.split("/").filter(Boolean);
        parts.pop();
        return parts.length === 0 ? "." : parts.join("/");
      });
    } else {
      setCurrentPath((prev) => (prev === "." ? dirname : `${prev}/${dirname}`));
    }
  };

  const handleFileClick = (file: FileEntry) => {
    setSelectedFile(file);
    setDialogOpen(true);
  };

  // The list as shown. Sorted on a copy: the cached answer stays as the
  // server sent it.
  const shown = useMemo(() => {
    if (!data) return undefined;
    const { directories, files } = sortFileList(data, preferences);
    return {
      directories: directories.filter((d) => isWanted(d.dirname, wanted)),
      files: files.filter((f) => isWanted(f.filename, wanted)),
    };
  }, [data, preferences, wanted]);
  const shownPrinted = useMemo(() => {
    const files = printed.data?.files ?? [];
    return (view === "frequent" ? mostPrinted(files) : files).filter((f) =>
      isWanted(f.path, wanted),
    );
  }, [printed.data, view, wanted]);

  // How many names have what is looked for in them.
  const found =
    view === "all"
      ? shown && shown.directories.length + shown.files.length
      : printed.data && shownPrinted.length;

  const handleUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    if (files.length === 0) return;
    // The button says it is unavailable while files are being sent.
    if (!uploads.busy) uploads.enqueue(files, currentPath);
    // Lets the same file be picked again after a refusal.
    e.target.value = "";
  };

  const carriesFiles = (e: React.DragEvent) =>
    Array.from(e.dataTransfer?.types ?? []).includes("Files");
  const dropArea = {
    onDragEnter: (e: React.DragEvent) => {
      if (!carriesFiles(e)) return;
      e.preventDefault();
      dragDepth.current += 1;
      setDragging(!onlyWatched);
    },
    // Without this the browser does not take a drop.
    onDragOver: (e: React.DragEvent) => {
      if (carriesFiles(e)) e.preventDefault();
    },
    onDragLeave: (e: React.DragEvent) => {
      if (!carriesFiles(e)) return;
      dragDepth.current = Math.max(0, dragDepth.current - 1);
      if (dragDepth.current === 0) setDragging(false);
    },
    onDrop: (e: React.DragEvent) => {
      if (!carriesFiles(e)) return;
      // Else the browser opens the file in place of the page.
      e.preventDefault();
      dragDepth.current = 0;
      setDragging(false);
      const files = Array.from(e.dataTransfer.files);
      if (files.length > 0 && !onlyWatched) uploads.enqueue(files, currentPath);
    },
  };

  const handleCreateFolder = () => {
    const name = newFolderName.trim();
    if (!name || createFolderMutation.isPending) return;
    createFolderMutation.mutate(name);
  };

  const shownPath = currentPath === "." ? "/" : `/${currentPath}`;
  const control =
    "h-11 rounded-lg border border-input bg-background px-4 text-base focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
  const row =
    "flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

  return (
    <div className="container pb-6 pt-1 lg:pt-6" {...focus.area}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold">{t("files.heading")}</h1>
          {view === "all" && currentPath !== "." && (
            <p
              className="text-muted-foreground [overflow-wrap:anywhere]"
              aria-hidden
            >
              {shownPath}
            </p>
          )}
          {view === "all" && data?.free_bytes != null && (
            <p className="text-sm text-muted-foreground">
              {t("files.free", { size: fileSize(data.free_bytes) })}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            className="hidden"
            tabIndex={-1}
            aria-hidden
            onChange={handleUpload}
          />
          {!onlyWatched && (
            <Button
              aria-disabled={uploads.busy}
              onClick={() => {
                if (!uploads.busy) fileInputRef.current?.click();
              }}
            >
              <Upload aria-hidden />
              {t("files.upload")}
            </Button>
          )}
          {/* In the menu of all the files on a phone, where there is no room. */}
          <Button asChild variant="secondary" className="hidden sm:inline-flex">
            <Link to="/files/test-pieces">{t("testPieces.open")}</Link>
          </Button>
          {view === "all" && (
            <More label={t("common.more")}>
              <Button
                asChild
                variant="ghost"
                className="justify-start sm:hidden"
              >
                <Link to="/files/test-pieces">
                  <Blocks aria-hidden />
                  {t("testPieces.open")}
                </Link>
              </Button>
              <Button
                variant="ghost"
                className="justify-start"
                onClick={() => setNewFolderOpen(true)}
              >
                <FolderPlus aria-hidden />
                {t("files.newFolder")}
              </Button>
              <Button
                variant="ghost"
                className="justify-start"
                onClick={() => setTidying(true)}
              >
                <Eraser aria-hidden />
                {t("tidy.open")}
              </Button>
              {currentPath !== "." && (
                <Button
                  variant="ghost"
                  className="justify-start"
                  onClick={() => setMovingFolder(true)}
                >
                  <Pencil aria-hidden />
                  {t("move.openFolder")}
                </Button>
              )}
              <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg px-5 font-semibold hover:bg-accent">
                <input
                  type="checkbox"
                  checked={!preferences.hideHidden}
                  onChange={(event) =>
                    changePreferences({ hideHidden: !event.target.checked })
                  }
                  className="h-5 w-5 shrink-0 accent-signal-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                />
                {t("files.showHidden")}
              </label>
            </More>
          )}
        </div>
      </div>

      {onlyWatched && (
        <div className="mb-4">
          <OnlyWatched />
        </div>
      )}

      {isRoomShort && (
        <div className="card mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
          <p className="flex min-w-0 items-center gap-2">
            <TriangleAlert
              className="h-5 w-5 shrink-0 text-warning"
              aria-hidden
            />
            {t("tidy.short")}
          </p>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setTidying(true)}
          >
            {t("tidy.open")}
          </Button>
        </div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <div
          role="group"
          aria-label={t("files.show")}
          className="flex flex-wrap gap-2"
        >
          {VIEWS.map((one) => (
            <Button
              key={one}
              size="sm"
              className="border-2"
              variant={one === view ? "chosen" : "secondary"}
              aria-pressed={one === view}
              onClick={() =>
                setAddress(one === "all" ? {} : { show: one }, {
                  replace: true,
                })
              }
            >
              {t(`files.show.${one}`)}
            </Button>
          ))}
        </div>
        <input
          type="search"
          value={wanted}
          aria-label={t("files.search")}
          placeholder={t("files.search")}
          onChange={(e) => setWanted(e.target.value)}
          className={`${control} min-w-0 flex-1 basis-56`}
        />
        {/* For those who do not see the list change as they type. */}
        <span aria-live="polite" className="sr-only">
          {wanted.trim() && found !== undefined
            ? found === 0
              ? t("files.noneFound")
              : t("files.found", { count: found })
            : ""}
        </span>
        {view === "all" && (
          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
            <label
              htmlFor="file-sort"
              className="text-sm text-muted-foreground"
            >
              {t("files.sort")}
            </label>
            <select
              id="file-sort"
              value={`${preferences.key}-${preferences.direction}`}
              onChange={(e) => {
                const [key, direction] = e.target.value.split("-");
                changePreferences({
                  key: key as FileListPreferences["key"],
                  direction: direction as FileListPreferences["direction"],
                });
              }}
              className={`${control} min-w-0 max-w-full`}
            >
              {SORT_OPTIONS.map(({ value }) => (
                <option key={value} value={value}>
                  {t(`files.sort.${value}`)}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Where focus goes when the list changes under it: the row that
          was pressed is gone with the folder it was in. Also where files
          are dropped. */}
      <div
        ref={listRef}
        tabIndex={-1}
        role="region"
        aria-label={
          view === "all"
            ? t("files.folder", { path: shownPath })
            : t(`files.show.${view}`)
        }
        className={`card overflow-hidden focus:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          dragging ? "border-2 border-dashed border-signal-ink" : ""
        }`}
        {...dropArea}
      >
        {/* Said in words, not by the border alone. Only for those who drag,
            so it is not read out. */}
        {dragging && (
          <p
            className="flex items-center justify-center gap-2 border-b bg-muted px-3 py-3 text-sm font-medium"
            aria-hidden
          >
            <Upload className="h-4 w-4" aria-hidden />
            {t("files.dropHere")}
          </p>
        )}
        {isLoading ? (
          <div role="status" className="flex items-center justify-center py-16">
            <Loader2
              className="h-6 w-6 animate-spin text-signal-ink"
              aria-hidden
            />
            <span className="ml-2 text-sm text-muted-foreground">
              {t("files.loading")}
            </span>
          </div>
        ) : saidByThePage(error) ? null : error ? (
          <div
            role="alert"
            className="flex flex-col items-center px-6 py-12 text-center"
          >
            <TriangleAlert className="h-8 w-8 text-danger" aria-hidden />
            <h2 className="mt-3 text-lg font-semibold">
              {t("files.error.title")}
            </h2>
            <p className="mt-1 max-w-prose text-sm text-muted-foreground">
              <ErrorLine error={error} />
            </p>
            <Button
              variant="secondary"
              className="mt-4"
              onClick={() => refetch()}
            >
              {t("files.error.retry")}
            </Button>
            {view === "all" && currentPath !== "." && (
              // The folder may be gone: a way out other than reloading.
              <Button
                variant="ghost"
                className="mt-2 gap-2"
                onClick={() => handleDirectoryClick("..")}
              >
                <CornerLeftUp className="h-4 w-4" aria-hidden />
                {t("files.up")}
              </Button>
            )}
          </div>
        ) : view !== "all" ? (
          shownPrinted.length > 0 ? (
            <div className="p-3">
              <PrintedFiles files={shownPrinted} onOpen={handleFileClick} />
            </div>
          ) : (
            <p className="px-6 py-12 text-center text-sm text-muted-foreground">
              {t(wanted.trim() ? "files.noneFound" : `files.none.${view}`)}
            </p>
          )
        ) : (
          <ul className="divide-y">
            {currentPath !== "." && (
              <li>
                <button
                  onClick={() => handleDirectoryClick("..")}
                  aria-label={t("files.up")}
                  className={row}
                >
                  <CornerLeftUp
                    className="mx-4 h-6 w-6 shrink-0 text-muted-foreground"
                    aria-hidden
                  />
                  <span className="font-medium" aria-hidden>
                    ..
                  </span>
                </button>
              </li>
            )}

            {shown?.directories.map((dir: DirectoryEntry) => (
              <li key={dir.dirname}>
                <button
                  onClick={() => handleDirectoryClick(dir.dirname)}
                  aria-label={t("files.openFolder", { name: dir.dirname })}
                  className={row}
                >
                  <Folder
                    className="mx-4 h-6 w-6 shrink-0 text-muted-foreground"
                    aria-hidden
                  />
                  <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3">
                    <span className="min-w-0 flex-1 basis-32 font-medium [overflow-wrap:anywhere]">
                      {dir.dirname}
                    </span>
                    {!!dir.last_modified && (
                      <span className="shrink-0 text-sm text-muted-foreground">
                        {date(dir.last_modified)}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            ))}

            {shown?.files.map((file: FileEntry) => (
              <li key={file.filename}>
                <button onClick={() => handleFileClick(file)} className={row}>
                  {file.can_be_printed ? (
                    <Thumbnail file={file} className="h-14 w-14" />
                  ) : (
                    <FileText
                      className="mx-4 h-6 w-6 shrink-0 text-muted-foreground"
                      aria-hidden
                    />
                  )}
                  {/* On a phone the name has the whole width. */}
                  <span className="flex min-w-0 flex-1 flex-col gap-x-3 sm:flex-row sm:flex-wrap sm:items-center">
                    <span className="min-w-0 flex-1 font-medium [overflow-wrap:anywhere] sm:basis-40">
                      {file.filename}
                    </span>
                    {/* Elsewhere, columns: one figure under the other. */}
                    <span className="flex flex-wrap items-center gap-x-3 text-sm text-muted-foreground sm:ml-auto sm:tabular-nums">
                      {file.can_be_printed && (
                        <span className="flex items-center gap-1 empty:hidden sm:w-[calc(7rem*var(--letters))] sm:justify-end sm:empty:flex">
                          {!!file.print_time_secs && (
                            <>
                              <Clock className="h-3 w-3" aria-hidden />
                              <span className="sr-only">
                                {t("files.printTime", {
                                  time: duration(
                                    file.expected_secs ?? file.print_time_secs,
                                  ),
                                })}
                              </span>
                              <span aria-hidden>
                                {duration(
                                  file.expected_secs ?? file.print_time_secs,
                                )}
                              </span>
                            </>
                          )}
                        </span>
                      )}
                      {/* 0 is what the server says of a link that leads
                        nowhere: no size, no date, rather than 1970. */}
                      <span className="empty:hidden sm:w-[calc(5rem*var(--letters))] sm:text-right sm:empty:block">
                        {!!file.size_bytes && fileSize(file.size_bytes)}
                      </span>
                      <span className="hidden sm:block sm:w-[calc(6rem*var(--letters))] sm:text-right">
                        {!!file.last_modified && date(file.last_modified)}
                      </span>
                      {!file.can_be_printed && (
                        <span className="sm:order-first sm:w-[calc(7rem*var(--letters))] sm:text-right">
                          {t("files.notPrintable")}
                        </span>
                      )}
                    </span>
                  </span>
                </button>
              </li>
            ))}

            {data &&
              shown &&
              shown.directories.length === 0 &&
              shown.files.length === 0 && (
                <li className="py-12 text-center text-sm text-muted-foreground">
                  {data.directories.length === 0 && data.files.length === 0
                    ? t("files.empty")
                    : wanted.trim()
                      ? t("files.noneFound")
                      : t("files.onlyHidden")}
                </li>
              )}
          </ul>
        )}
      </div>

      <FileDetailDialog
        file={selectedFile}
        open={dialogOpen}
        onOpenChange={setDialogOpen}
      />

      <TidyDialog open={tidying} onOpenChange={setTidying} />

      <MoveDialog
        path={currentPath}
        kind="folder"
        notNow={
          uploads.folders.some((one) => `${one}/`.startsWith(`${currentPath}/`))
            ? t("error.transfer_in_progress")
            : undefined
        }
        open={movingFolder}
        onOpenChange={setMovingFolder}
        onMoved={setCurrentPath}
      />

      <Dialog open={newFolderOpen} onOpenChange={setNewFolderOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("files.newFolder")}</DialogTitle>
            <DialogDescription>
              {t("files.newFolder.in", { path: shownPath })}
            </DialogDescription>
          </DialogHeader>
          <form
            className="grid gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              handleCreateFolder();
            }}
          >
            <div className="grid gap-1.5">
              <label htmlFor="new-folder-name" className="text-sm font-medium">
                {t("files.newFolder.name")}
              </label>
              <input
                id="new-folder-name"
                autoFocus
                autoComplete="off"
                value={newFolderName}
                aria-invalid={folderError !== null}
                aria-describedby={folderError ? "new-folder-error" : undefined}
                onChange={(e) => {
                  setNewFolderName(e.target.value);
                  setFolderError(null);
                }}
                className="flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              {folderError && (
                <p
                  id="new-folder-error"
                  role="alert"
                  className="text-sm leading-relaxed text-danger"
                >
                  {folderError}
                </p>
              )}
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setNewFolderOpen(false)}
              >
                {t("common.cancel")}
              </Button>
              <Button
                type="submit"
                disabled={!newFolderName.trim()}
                // Said to be unavailable while it works rather than
                // switched off, which would drop the focus it has.
                aria-disabled={createFolderMutation.isPending}
              >
                {createFolderMutation.isPending ? (
                  <>
                    <Loader2
                      className="mr-1.5 h-3.5 w-3.5 animate-spin"
                      aria-hidden
                    />
                    {t("files.newFolder.creating")}
                  </>
                ) : (
                  t("files.newFolder.create")
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
