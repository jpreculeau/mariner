export type PrinterStatus = "idle" | "printing" | "paused" | "offline";

export interface PrintStatusResponse {
  state: string;
  selected_file: string;
  progress: number;
  current_layer?: number;
  layer_count?: number;
  print_time_secs?: number;
  time_left_secs?: number;
}

export interface FileEntry {
  filename: string;
  path: string;
  can_be_printed: boolean;
  print_time_secs?: number;
  size_bytes?: number;
  /** Seconds since the epoch. */
  last_modified?: number;
}

export interface DirectoryEntry {
  dirname: string;
  /** Seconds since the epoch. */
  last_modified?: number;
}

export interface FileListResponse {
  files: FileEntry[];
  directories: DirectoryEntry[];
}

export interface FileDetailsResponse {
  filename: string;
  path: string;
  bed_size_mm: number[];
  height_mm: number;
  layer_count: number;
  layer_height_mm: number;
  resolution: number[];
  print_time_secs: number;
}

/**
 * A request the backend refused. For printer errors the backend sends a
 * title and a description that say what went wrong, such as a printer that
 * is still lifting the plate after a pause (HTTP 409).
 */
export class ApiError extends Error {
  readonly status: number;
  readonly title?: string;
  readonly description?: string;

  constructor(
    status: number,
    statusText: string,
    title?: string,
    description?: string,
  ) {
    super(`API error: ${status} ${statusText}`);
    this.name = "ApiError";
    this.status = status;
    this.title = title;
    this.description = description;
  }

  static async fromResponse(res: Response): Promise<ApiError> {
    let title: string | undefined;
    let description: string | undefined;
    try {
      const body: { title?: unknown; description?: unknown } = await res.json();
      if (typeof body.title === "string") title = body.title;
      if (typeof body.description === "string") description = body.description;
    } catch {
      // Not JSON, or no body: the status alone has to do.
    }
    return new ApiError(res.status, res.statusText, title, description);
  }
}

/** The token Flask writes into the page, if it rendered the page. */
function pageCsrfToken(): string | null {
  const meta = document.querySelector('meta[name="csrf-token"]');
  const token = meta?.getAttribute("content") ?? null;
  // The Vite dev server serves index.html as it is, so the tag still holds
  // the template expression instead of a token.
  if (!token || token.includes("{{")) return null;
  return token;
}

/**
 * The CSRF token for a request that changes something. Without one in the
 * page, it asks the backend for a fresh token every time, so a restarted
 * backend or an expired token never leaves a stale one behind.
 */
async function csrfToken(): Promise<string | null> {
  const token = pageCsrfToken();
  if (token) return token;
  try {
    const res = await fetch("/api/csrf_token");
    if (!res.ok) return null;
    const body: { csrf_token?: string } = await res.json();
    return body.csrf_token ?? null;
  } catch {
    return null;
  }
}

async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  const method = (options.method ?? "GET").toUpperCase();
  const csrf = method === "GET" ? pageCsrfToken() : await csrfToken();
  if (csrf) {
    headers["X-CSRFToken"] = csrf;
  }

  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }
  return res.json();
}

export const api = {
  async printStatus(): Promise<PrintStatusResponse> {
    return apiFetch<PrintStatusResponse>("/api/print_status");
  },

  async listFiles(path: string = "."): Promise<FileListResponse> {
    return apiFetch<FileListResponse>(
      `/api/list_files?path=${encodeURIComponent(path)}`,
    );
  },

  async fileDetails(filename: string): Promise<FileDetailsResponse> {
    return apiFetch<FileDetailsResponse>(
      `/api/file_details?filename=${encodeURIComponent(filename)}`,
    );
  },

  /**
   * `version` is ignored by the server. Browsers reuse an image they already
   * loaded from the same URL, so without it a replaced file would keep showing
   * its old preview.
   */
  filePreviewUrl(filename: string, version: number): string {
    return `/api/file_preview?filename=${encodeURIComponent(filename)}&v=${version}`;
  },

  async uploadFile(file: File, path: string = "."): Promise<void> {
    const formData = new FormData();
    formData.append("file", file);
    const csrf = await csrfToken();
    const headers: Record<string, string> = {};
    if (csrf) headers["X-CSRFToken"] = csrf;
    const q = new URLSearchParams({ path });
    const res = await fetch(`/api/upload_file?${q.toString()}`, {
      method: "POST",
      headers,
      body: formData,
    });
    if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  },

  async deleteFile(filename: string): Promise<void> {
    await apiFetch(
      `/api/delete_file?filename=${encodeURIComponent(filename)}`,
      {
        method: "POST",
      },
    );
  },

  async createDirectory(parentPath: string, name: string): Promise<void> {
    const params = new URLSearchParams({
      path: parentPath,
      name,
    });
    await apiFetch(`/api/create_directory?${params.toString()}`, {
      method: "POST",
    });
  },

  async hostShutdown(): Promise<void> {
    await apiFetch("/api/host/shutdown", { method: "POST" });
  },

  async hostReboot(): Promise<void> {
    await apiFetch("/api/host/reboot", { method: "POST" });
  },

  async printerCommand(
    command: "start_print" | "pause_print" | "resume_print" | "cancel_print",
    filename?: string,
  ): Promise<void> {
    const params = filename ? `?filename=${encodeURIComponent(filename)}` : "";
    await apiFetch(`/api/printer/command/${command}${params}`, {
      method: "POST",
    });
  },
};

export function mapPrinterState(state: string): PrinterStatus {
  switch (state) {
    case "PRINTING":
    case "STARTING_PRINT":
      return "printing";
    case "PAUSED":
      return "paused";
    case "CLOSED":
      return "offline";
    default:
      return "idle";
  }
}

export function formatTime(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
