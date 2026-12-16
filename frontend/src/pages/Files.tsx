import { useState, useRef, useEffect, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  formatFileSize,
  formatTime,
  type FileEntry,
  type DirectoryEntry,
} from "@/lib/api";
import {
  SORT_OPTIONS,
  loadPreferences,
  savePreferences,
  sortFileList,
  type FileListPreferences,
  type SortDirection,
  type SortKey,
} from "@/lib/fileSort";
import { cn } from "@/lib/utils";
import { FileDetailDialog } from "@/components/FileDetailDialog";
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
import {
  Folder,
  FileText,
  Layers,
  Clock,
  Upload,
  Loader2,
  ArrowLeft,
  FolderPlus,
  Eye,
  EyeOff,
} from "lucide-react";

function FileIcon({ canBePrinted }: { canBePrinted: boolean }) {
  if (canBePrinted) return <Layers className="h-4 w-4 text-primary" />;
  return <FileText className="h-4 w-4 text-muted-foreground" />;
}

function formatModified(secondsSinceEpoch: number): string {
  return new Date(secondsSinceEpoch * 1000).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** Whether a drag carries files, as opposed to text or a link. */
function draggingFiles(e: React.DragEvent): boolean {
  return Array.from(e.dataTransfer?.types ?? []).includes("Files");
}

interface PendingUpload {
  file: File;
  path: string;
}

export default function Files() {
  const [currentPath, setCurrentPath] = useState(".");
  const [selectedFile, setSelectedFile] = useState<FileEntry | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [newFolderOpen, setNewFolderOpen] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const [preferences, setPreferences] =
    useState<FileListPreferences>(loadPreferences);
  const [dragging, setDragging] = useState(false);
  const [waitingUploads, setWaitingUploads] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const dragDepth = useRef(0);
  const uploadQueue = useRef<PendingUpload[]>([]);
  const uploadRunning = useRef(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["files", currentPath],
    queryFn: () => api.listFiles(currentPath),
  });

  const listing = useMemo(
    () => (data ? sortFileList(data, preferences) : undefined),
    [data, preferences],
  );

  const updatePreferences = (change: Partial<FileListPreferences>) => {
    setPreferences((prev) => {
      const next = { ...prev, ...change };
      savePreferences(next);
      return next;
    });
  };

  const createFolderMutation = useMutation({
    mutationFn: (name: string) => api.createDirectory(currentPath, name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files", currentPath] });
      toast.success("Folder created");
      setNewFolderOpen(false);
      setNewFolderName("");
    },
    onError: (err: Error) => {
      toast.error(err.message || "Could not create folder");
    },
  });

  const uploadMutation = useMutation({
    mutationFn: ({ file, path }: { file: File; path: string }) =>
      api.uploadFile(file, path),
    onSuccess: (_data, { file, path }) => {
      queryClient.invalidateQueries({ queryKey: ["files", path] });
      toast.success(`${file.name} uploaded`);
    },
    onError: (err: Error, { file }) => {
      toast.error(`Could not upload ${file.name}`, {
        description: err.message,
      });
    },
  });

  useEffect(() => {
    if (!newFolderOpen) setNewFolderName("");
  }, [newFolderOpen]);

  /**
   * Uploads one file at a time, in the order they were picked or dropped.
   * Files dropped while an upload is running wait their turn. Each upload
   * reports its own success or failure, and a failure does not stop the rest.
   */
  const queueUploads = async (files: File[], path: string) => {
    uploadQueue.current.push(...files.map((file) => ({ file, path })));
    setWaitingUploads(uploadQueue.current.length);
    if (uploadRunning.current) return;
    uploadRunning.current = true;
    try {
      let next: PendingUpload | undefined;
      while ((next = uploadQueue.current.shift())) {
        setWaitingUploads(uploadQueue.current.length);
        try {
          await uploadMutation.mutateAsync(next);
        } catch {
          // Already reported by the mutation's onError.
        }
      }
    } finally {
      uploadRunning.current = false;
    }
  };

  const uploading = uploadMutation.isPending || waitingUploads > 0;

  const handleDirectoryClick = (dirname: string) => {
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

  const handleUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    // Clear the input whatever the outcome. Browsers fire no change event for
    // the file that is already selected, so a failed upload could not be
    // retried without reloading the page.
    e.target.value = "";
    if (files.length === 0) return;
    queueUploads(files, currentPath);
  };

  // dragenter and dragleave fire for every child the pointer crosses, so
  // count them to know when the drag has really left the page.
  const handleDragEnter = (e: React.DragEvent) => {
    if (!draggingFiles(e)) return;
    e.preventDefault();
    dragDepth.current += 1;
    setDragging(true);
  };

  const handleDragOver = (e: React.DragEvent) => {
    if (!draggingFiles(e)) return;
    // Without this the browser opens the dropped file instead.
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  };

  const handleDragLeave = (e: React.DragEvent) => {
    if (!draggingFiles(e)) return;
    dragDepth.current = Math.max(0, dragDepth.current - 1);
    if (dragDepth.current === 0) setDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    if (!draggingFiles(e)) return;
    e.preventDefault();
    dragDepth.current = 0;
    setDragging(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) queueUploads(files, currentPath);
  };

  const handleCreateFolder = () => {
    const name = newFolderName.trim();
    if (!name) return;
    createFolderMutation.mutate(name);
  };

  return (
    <div
      className="container py-6"
      data-testid="files-page"
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">File Manager</h1>
          <p className="text-sm text-muted-foreground">
            {currentPath === "." ? "/" : `/${currentPath}`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            className="hidden"
            onChange={handleUpload}
          />
          <select
            aria-label="Sort files"
            value={`${preferences.key}-${preferences.direction}`}
            onChange={(e) => {
              const [key, direction] = e.target.value.split("-") as [
                SortKey,
                SortDirection,
              ];
              updatePreferences({ key, direction });
            }}
            className="h-8 rounded-md border border-input bg-background px-2 text-xs shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {SORT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <Button
            variant="outline"
            size="sm"
            className={cn(
              "gap-1.5",
              preferences.hideHidden && "border-primary/50 text-primary",
            )}
            aria-label="Hide hidden files"
            aria-pressed={preferences.hideHidden}
            title={
              preferences.hideHidden
                ? "Hidden files are not shown"
                : "Hidden files are shown"
            }
            onClick={() =>
              updatePreferences({ hideHidden: !preferences.hideHidden })
            }
          >
            {preferences.hideHidden ? (
              <EyeOff className="h-3.5 w-3.5" />
            ) : (
              <Eye className="h-3.5 w-3.5" />
            )}
            <span className="hidden sm:inline">Hide hidden files</span>
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5"
            onClick={() => setNewFolderOpen(true)}
          >
            <FolderPlus className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">New folder</span>
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
          >
            {uploading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Upload className="h-3.5 w-3.5" />
            )}
            <span className="hidden sm:inline">
              {uploading
                ? waitingUploads > 0
                  ? `Uploading… (${waitingUploads} waiting)`
                  : "Uploading…"
                : "Upload"}
            </span>
          </Button>
        </div>
      </div>

      <div
        className={cn(
          "relative rounded-lg border bg-card transition-colors",
          dragging && "border-primary",
        )}
      >
        {dragging && (
          <div className="pointer-events-none absolute inset-0 z-10 flex min-h-32 flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-primary bg-primary/10 backdrop-blur-[1px]">
            <Upload className="h-6 w-6 text-primary" />
            <p className="text-sm font-medium">
              Drop files to upload to{" "}
              <span className="font-mono">
                {currentPath === "." ? "/" : `/${currentPath}`}
              </span>
            </p>
          </div>
        )}
        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
            <span className="ml-2 text-sm text-muted-foreground">
              Loading files...
            </span>
          </div>
        ) : (
          <div className="divide-y">
            {/* Back button */}
            {currentPath !== "." && (
              <button
                onClick={() => handleDirectoryClick("..")}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm transition-colors hover:bg-muted"
              >
                <ArrowLeft className="h-3.5 w-3.5 text-muted-foreground" />
                <Folder className="h-4 w-4 text-primary" />
                <span className="font-medium">..</span>
              </button>
            )}

            {/* Directories */}
            {listing?.directories.map((dir: DirectoryEntry) => (
              <button
                key={dir.dirname}
                onClick={() => handleDirectoryClick(dir.dirname)}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm transition-colors hover:bg-muted"
              >
                <Folder className="h-4 w-4 text-primary" />
                <span className="font-medium">{dir.dirname}</span>
              </button>
            ))}

            {/* Files */}
            {listing?.files.map((file: FileEntry) => (
              <button
                key={file.filename}
                onClick={() => handleFileClick(file)}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm transition-colors hover:bg-muted"
              >
                <FileIcon canBePrinted={file.can_be_printed} />
                <span className="min-w-0 flex-1 truncate font-mono text-sm">
                  {file.filename}
                </span>
                {/* Fixed widths keep the columns lined up between rows. */}
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  <span className="hidden w-24 text-right tabular-nums md:inline">
                    {file.last_modified !== undefined &&
                      formatModified(file.last_modified)}
                  </span>
                  <span className="hidden w-16 text-right tabular-nums sm:inline">
                    {file.size_bytes !== undefined &&
                      formatFileSize(file.size_bytes)}
                  </span>
                  <span className="hidden w-16 items-center justify-end gap-1 sm:flex">
                    {!!file.print_time_secs && (
                      <>
                        <Clock className="h-3 w-3" />
                        {formatTime(file.print_time_secs)}
                      </>
                    )}
                  </span>
                  <span className="flex w-10 justify-end">
                    {file.can_be_printed && (
                      <span className="rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase text-primary">
                        print
                      </span>
                    )}
                  </span>
                </div>
              </button>
            ))}

            {/* Empty state */}
            {listing &&
              listing.directories.length === 0 &&
              listing.files.length === 0 && (
                <div className="py-12 text-center text-sm text-muted-foreground">
                  No files found in this directory. Drop files here to upload
                  them.
                </div>
              )}
          </div>
        )}
      </div>

      <FileDetailDialog
        file={selectedFile}
        open={dialogOpen}
        onOpenChange={setDialogOpen}
      />

      <Dialog open={newFolderOpen} onOpenChange={setNewFolderOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>New folder</DialogTitle>
            <DialogDescription>
              Create a folder in{" "}
              <span className="font-mono text-foreground">
                {currentPath === "." ? "/" : `/${currentPath}`}
              </span>
              .
            </DialogDescription>
          </DialogHeader>
          <input
            autoFocus
            value={newFolderName}
            onChange={(e) => setNewFolderName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleCreateFolder();
            }}
            placeholder="Folder name"
            className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
          <DialogFooter>
            <Button
              type="button"
              variant="ghost"
              onClick={() => setNewFolderOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              disabled={!newFolderName.trim() || createFolderMutation.isPending}
              onClick={handleCreateFolder}
            >
              {createFolderMutation.isPending ? (
                <>
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                  Creating…
                </>
              ) : (
                "Create"
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
