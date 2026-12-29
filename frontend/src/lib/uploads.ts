import type { ReactNode } from "react";
import { createContext, useContext } from "react";

/** A file being sent, and how much of it has gone: from 0 to 1. */
export interface Sending {
  name: string;
  /** The folder it goes to. */
  path: string;
  fraction: number;
}

/** An upload the server refused but that the reader may still confirm. */
export interface RefusedUpload {
  file: File;
  path: string;
  reason: ReactNode;
}

export interface Uploads {
  /** The upload under way, if any. One at a time. */
  sending: Sending | null;
  /** Whether files are being sent, or are waiting their turn. */
  busy: boolean;
  /** How many files are waiting behind the one under way. */
  waiting: number;
  /** The folders files are being sent to, are to be, or may still be. */
  folders: string[];
  /**
   * Send files to a folder, one after another, in order. Taken while
   * another is under way: they wait for their turn.
   */
  enqueue: (files: File[], path: string) => void;
  /** Give up on the upload under way. */
  cancel: () => void;
  refused: RefusedUpload | null;
  /** Send the refused file all the same: the reader says the printer is off. */
  confirmRefused: () => void;
  dismissRefused: () => void;
}

export const UploadsContext = createContext<Uploads | null>(null);

export function useUploads(): Uploads {
  const uploads = useContext(UploadsContext);
  if (!uploads) throw new Error("useUploads needs an UploadProvider above it");
  return uploads;
}
