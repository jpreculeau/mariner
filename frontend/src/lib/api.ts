import { followToHttps } from "./https";
import { forget, remember, remembered } from "@/lib/storage";
import type {
  AssertionBody,
  CreationOptions,
  RequestOptions,
} from "@/lib/webauthn";

export type PrinterStatus = "idle" | "printing" | "paused" | "offline";

export interface PrintStatusResponse {
  state: string;
  selected_file: string;
  progress: number;
  current_layer?: number;
  layer_count?: number;
  print_time_secs?: number;
  /** How long it should take by the prints before it, where they say so. */
  expected_secs?: number;
  time_left_secs?: number;
  /** When the print is expected to end, seconds since the epoch; null
   * while paused, a pause putting it off by its own length. */
  ends_at?: number | null;
  /** Where the time left comes from: "observed" from the layers seen so
   * far; while too few are in, "file" from the slicer's estimate, or
   * "history" from that estimate corrected by the prints before. */
  time_left_source?: "file" | "history" | "observed";
  /** The pause to see that the print holds, when one was asked for. */
  adhesion_check?: AdhesionCheck | null;
  /** Told, when the printer does not say how far it is: not 0 %. */
  progress_unknown?: boolean;
  /** Told, when the printer is given no command and no file. */
  only_watched?: boolean;
  /** Told, when the printer no longer answers and was last seen printing. */
  last_seen?: LastSeen;
  /** Told, when the supply of Meepearl's computer weakened in this print, or
   * in the last one, and nobody has said to have read it. */
  supply?: SupplyWeakened;
  /** Told, when the camera saw nothing grow under the plate any more in this
   * print, or in the last one, and nobody has said to have read it. */
  not_growing?: NotGrowing;
}

/** A print that a camera no longer sees growing. */
export interface NotGrowing {
  /** That of the print. */
  id: string;
  file: string;
  /** When it was noticed, seconds since the epoch. */
  since: number;
}

/** How often the computer was under voltage in a print, and when. */
export interface SupplyWeakened {
  /** That of the print. */
  id: string;
  file: string;
  times: number;
  /** Meepearl restarted meanwhile: what it saw before is not all known. */
  at_least: boolean;
  first_at: number;
  last_at: number;
}

/** What a print was doing when it was last heard of. */
export interface LastSeen extends Omit<
  PrintStatusResponse,
  "adhesion_check" | "only_watched" | "last_seen" | "supply" | "not_growing"
> {
  /** Seconds since the epoch. */
  seen_at: number;
}

export interface AdhesionCheck {
  progress:
    | "searching"
    | "planned"
    | "nowhere"
    | "asked"
    | "paused"
    | "missed"
    | "failed";
  /** The layer to pause at, once it is known. */
  pause_at: number | null;
}

/** A print that has ended. */
export interface LastPrint {
  filename: string;
  /** Unknown: Meepearl could not tell how it ended. */
  outcome: "completed" | "stopped" | "unknown";
  /** Seconds since the epoch. */
  begin_time: number;
  /** Seconds since the epoch. */
  end_time: number;
  /** Null where the outcome is unknown. */
  duration_secs: number | null;
  layers_printed: number;
  layer_count: number;
  /** Null where the file did not say. */
  resin_volume_ml: number | null;
  resin_weight_g: number | null;
  resin_cost: number | null;
  /** ISO 4217 code for the cost, or null when it could not be told. */
  resin_currency: string | null;
  /** The resin that was in the vat; null where that was not said. */
  resin_name?: string | null;
  /** Null where no sensor said how warm it was. */
  temperature: { low: number; high: number; unit: string } | null;
  /** Its file was deleted or renamed since. */
  file_gone: boolean;
  /** What its video is asked by; null where there is none. */
  timelapse: string | null;
}

export interface LastPrintResponse {
  /** Null when no print has ended yet. */
  last_print: LastPrint | null;
}

/** What the prints of the history add up to; null where none of them says. */
export interface PrintTotals {
  completed: number;
  stopped: number;
  unknown: number;
  duration_secs: number | null;
  resin_volume_ml: number | null;
  resin_weight_g: number | null;
  resin_cost: number | null;
  resin_currency: string | null;
}

export interface PrintHistory {
  /** How many prints are kept; 0 where the settings say to keep none. */
  kept_at_most: number;
  /** Newest first. */
  prints: LastPrint[];
  totals: PrintTotals;
}

export interface FileEntry {
  filename: string;
  path: string;
  can_be_printed: boolean;
  print_time_secs?: number;
  /** How long it should take by the prints before it, where they say so. */
  expected_secs?: number;
  size_bytes?: number;
  /** Seconds since the epoch. */
  last_modified?: number;
}

/** The resins somebody has, and the name of the one in the vat, if said. */
export interface Resins {
  resins: { name: string; /** Written #rrggbb. */ colour: string }[];
  in_vat: string | null;
}

/** How the prints of one file went. */
export interface FilePrints {
  completed: number;
  stopped: number;
  /** Those of which Meepearl did not see the end. */
  unknown: number;
  last_outcome: LastPrint["outcome"];
  last_resin?: string | null;
  /** Seconds since the epoch. */
  last_end_time: number;
}

/** A file printed before, and still there. */
export interface PrintedFile extends FileEntry {
  prints: FilePrints;
}

/** The room on the drive, and the files printed to their end, that could make
 * some: the one printed longest ago first. */
export interface Tidying extends Room {
  is_short: boolean;
  /** What is to be freed for room not to be short any more. */
  short_by_bytes: number;
  files: {
    path: string;
    /** Which file it is, to delete that one and no other of its name. */
    version: string;
    size_bytes: number;
    /** Seconds since the epoch. */
    last_end_time: number;
    prints: number;
  }[];
}

export interface DirectoryEntry {
  dirname: string;
  /** Seconds since the epoch. */
  last_modified?: number;
}

export interface FileListResponse {
  /** Room left on the drive; not said by an older server. */
  free_bytes?: number;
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
  /** How long it should take by the prints before it, where they say so. */
  expected_secs?: number;
  /** Null where the file does not say. */
  resin_volume_ml: number | null;
  resin_weight_g: number | null;
  resin_cost: number | null;
  /** ISO 4217 code for the cost, or null when it could not be told. */
  resin_currency: string | null;
  /** Set where the file was sliced for another printer than this one. */
  misfit: Misfit | null;
  /** Whether it is known to be for this printer, as the settings have it. */
  fits?: boolean;
  /** Null where it was never printed. */
  prints: FilePrints | null;
  /** What the vat holds, where the print takes more than that. */
  vat_ml: number | null;
  /** Whether its print is paused to see that it holds, unless told
   * otherwise; null where that cannot be done. */
  adhesion_check: boolean | null;
  /** How high the printer goes, where the file is taller than that. */
  too_tall_mm: number | null;
  inside: FileInside;
}

/** What was found going through a file. Not all damage is. */
export interface FileInside {
  /** Not yet: it is not gone through while something prints. */
  done: boolean;
  found: "damaged" | "empty_layer" | null;
  /** The first is 1. Null where it is not known. */
  layer: number | null;
}

export interface Misfit {
  /** What tells: the pixels of the screen, or its size in millimetres. */
  differs: "resolution" | "size";
  file: number[];
  printer: number[];
  /** The printer the file names, if it names one. */
  sliced_for: string | null;
}

/** Whether a password is set, and whether this page is signed in. */
export interface AuthState {
  password_set: boolean;
  signed_in: boolean;
  /** Meepearl cannot reach what it keeps: its page stays shut. */
  unavailable?: boolean;
  /** The page is seen from outside the local network. */
  from_internet?: boolean;
  /** A one-time code is set up: asked for, from the Internet. */
  code_set?: boolean;
  /** The computer can be shut down or restarted from where the page is. */
  host_commands?: boolean;
  /** At least one access key is registered. */
  passkeys_set?: boolean;
  /** An access key can be used from where the page is. */
  passkeys_here?: boolean;
  /** The password is taken from where the page is (false: only an access
   * key, from the Internet). */
  password_here?: boolean;
}

/** What is true of every printer of one model. */
export interface PrinterProfile {
  brand: string;
  model: string;
  /** "WIDTHxHEIGHT", in pixels. */
  resolution: string;
  /** "XxYxZ", in millimetres. */
  xyz_size: string;
  /** Left out where it is not known. */
  vat_ml?: number;
  /** What it has of its own, and looks after by itself. */
  built_in?: EquipmentKind[];
  sources?: string[];
}

export interface PrinterProfiles {
  /** In order: those that come with Meepearl, and those that were added. */
  profiles: PrinterProfile[];
  added: PrinterProfile[];
}

/** The settings that can be changed from the page. */
export interface Settings {
  printer_profile: PrinterProfile | null;
  printer_display_name: string | null;
  uvtools_enabled: boolean;
  sdcp_enabled: boolean;
  assume_printer_off: boolean;
  adhesion_check: boolean;
  /** For how many minutes the resin is stirred before a print, 0 if it is not.
   * Not said by an older server. */
  stir_before_print?: number;
  /** After how many hours of rest it is, 0 for before each print. */
  stir_after_hours?: number;
  /** Asked which printer this is, somebody put it off. */
  printer_later?: boolean;
}

/** How Meepearl reaches the printer: its cable, or the network. */
export interface PrinterLink {
  kind: string;
  address: string;
  /** Whether one is kept: what it is is never told. */
  password_set?: boolean;
}

/** What is sent: without a password, the one that is kept stays. */
export type NewPrinterLink = Omit<PrinterLink, "password_set"> & {
  password?: string;
};

export interface SettingsResponse {
  settings: Settings;
  /** Null where it is not told: away from the local network. */
  printer_link?: PrinterLink | null;
  /** The kinds of file the printer takes, as [".ctb"]. */
  supported_extensions?: string[];
  /** A change waits for Meepearl to be started again. */
  restart_needed: boolean;
  /** Whether Meepearl can be restarted from the page. */
  can_restart: boolean;
  /** Nobody has said which printer this is, nor put it off. */
  ask_which_printer: boolean;
}

/** The resin is stirred by the plate, or drips off it. */
export type PlateWork = "stir" | "drip";

/** Why the plate stopped before its time. */
export type PlateWhy =
  | "printing"
  | "printer_silent"
  | "not_followed"
  | "too_low"
  | "too_quick"
  | "moves_already"
  | "refused"
  | "failed";

export interface PlateLook {
  /** Only on a printer reached by its cable. */
  possible: boolean;
  /** Whether a heater is set up that can be on while a print drips. */
  can_heat: boolean;
  /** How near the film it goes to stir the resin, in millimetres. Not said by an
   * older server, which knows no other way. */
  stirs_down_to?: number;
  moving: {
    id: string;
    what: PlateWork;
    /** Whether the heater came on; null if that was not asked, or not known. */
    heated: boolean | null;
    /** Null while the bottom of the vat is looked for. */
    ends_at: number | null;
    /** How many times a second it vibrates; null if it is not known. */
    per_second: number | null;
    /** The file that is printed once it is over, if any is. */
    then?: string | null;
    /** It was asked to stop, and does at the end of its move. */
    stops: boolean;
  } | null;
  ended: { id: string; what: PlateWork; why: PlateWhy } | null;
}

export interface RobotName {
  id: string;
  name: string;
}

/** What robots can be asked, and what they do. */
export interface RobotsLook {
  robots: RobotName[];
  /** One is waited for; "why" once somebody has to go and see it. */
  working: (RobotName & { why: string | null }) | null;
  /** Why one was asked for nothing. */
  ended: (RobotName & { why: string }) | null;
}

export interface Robot extends RobotName {
  /** A script of Home Assistant, or an address. */
  target: string;
  key_set: boolean;
  /** How long it may take. */
  minutes: number;
  /** How long after a print it is asked by itself; null for never. */
  after: number | null;
}

/** With no key, the one it has is left as it is. */
export type RobotToKeep = Omit<Robot, "key_set"> & { key: string | null };

export interface RobotSettings {
  robots: Robot[];
  home_assistant: boolean;
  prints_followed: boolean;
}

/** The printer in Apple's Home. */
export interface HomeKitLink {
  enabled: boolean;
  /** Not on a 32-bit system: what it takes does not come with the package. */
  possible: boolean;
  /** Null while it is not known: it takes a moment to be there. */
  paired: boolean | null;
  /** What to type on the iPhone, until one is paired. */
  code: string | null;
  problem: string | null;
  prints_followed: boolean;
}

/** The key of an application that follows the prints: never the key itself. */
export interface AppKey {
  id: string;
  name: string;
  given_at: number;
  last_used: number | null;
}

/** An application that waits to be let in. */
export interface AppRequest {
  id: string;
  name: string;
  from: string;
  secs_left: number;
  /** Let in, and yet to fetch its key: that can still be taken back. */
  allowed: boolean;
}

/** Applications made for OctoPrint, and what they are told. */
export interface AppsAnswer {
  enabled: boolean;
  running: boolean;
  problem: string | null;
  port: number;
  https: boolean;
  keys: AppKey[];
  most: number;
  requests: AppRequest[];
}

/** Why an MQTT broker does not take what it is told. */
export type MqttProblem =
  "unreachable" | "no_answer" | "certificate" | "not_secured" | "refused";

export interface MqttLink {
  enabled: boolean;
  host: string;
  port: number;
  secured: boolean;
  user: string;
  topic: string;
  /** Whether Home Assistant is to make a device of it by itself. */
  discovery: boolean;
  /** Whether Matterbridge is to make sensors of it, for Matter. */
  matterbridge: boolean;
  language: string;
  password_set: boolean;
  prints_followed: boolean;
  last: { at: number; problem: string | null } | null;
}

/** Why Home Assistant did not do what it was asked. */
export type HomeAssistantProblem =
  | "unreachable"
  | "no_answer"
  | "certificate"
  | "not_secured"
  | "token_refused"
  | "unknown_target"
  | "no_temperature"
  | "no_timer"
  /** Meepearl does not follow prints: it would not know when to stop. */
  | "not_followed"
  | "failed";

export type EquipmentKind = "heater" | "fan" | "light";
export type EquipmentToConfirm = "away" | "printing" | "heating";

export interface EquipmentOne {
  id: EquipmentKind;
  /** As Home Assistant says; null when it does not say, or cannot be asked. */
  state: "on" | "off" | null;
  /** What it stays on for, where Meepearl sees to that. */
  until: "print" | "printer" | "heater" | null;
  /** When it goes off otherwise, in seconds since 1970, if that is known. */
  off_at: number | null;
}

export interface EquipmentNow {
  equipment: EquipmentOne[];
  temperature: { degrees: number; unit: string } | null;
  problem: HomeAssistantProblem | null;
}

export interface EquipmentAnswer {
  /** Nothing was done: this is to be confirmed first. */
  confirm: EquipmentToConfirm | null;
  problem: HomeAssistantProblem | null;
  now: EquipmentNow | null;
}

/** Something that wears, and what it has done since it was changed. */
export interface UpkeepPart {
  id: "film" | "screen" | "filter";
  /** Layers for the film, seconds for the others. */
  used: number;
  /** How long it was in use. */
  secs: number;
  /** As `used`, whatever was changed since. */
  total: number;
  /** What is not counted: layers for the screen, seconds for the filter. */
  unknown: number;
  since: number | null;
  changed: boolean;
  can_undo: boolean;
  /** After how much to be reminded: layers for the film, hours otherwise. */
  limit: number | null;
  /** The same as `used` is counted, put off where it was still good. */
  remind_at: number | null;
  due: boolean;
  /** Counted by the prints: the fan is the printer's own. */
  while_printing: boolean;
  /** Up to when the fan is counted, where that is not about now. */
  counted_to: number | null;
}

export interface Upkeep {
  parts: UpkeepPart[];
}

export type UpkeepChange =
  | { changed: true }
  | { good: true }
  | { undo: true }
  | { limit: number | null };

/** It is not the temperature that was set for printing. */
export interface WarmthQuestion {
  code: "too_cold" | "too_hot" | "temperature_unknown";
  temperature: { degrees: number; unit: string } | null;
  /** The temperatures that were set, in degrees Celsius. */
  from: number;
  to: number;
  /** Whether Meepearl can switch a heater on. */
  heats: boolean;
}

export type NotStartedBecause =
  | "too_hot"
  | "too_long"
  | "temperature_unknown"
  | "printer_silent"
  | "printing"
  | "file_changed"
  | "settings_changed"
  | "heater_off"
  | "heater_silent"
  | "not_stirred"
  | "restarted"
  /** The printer did not take the file. */
  | "not_sent"
  | "failed"
  | "unsure";

/** The answer to a print asked for. */
export interface Started {
  /** The file goes to the printer first. */
  sending?: boolean;
  /** The resin is stirred first. */
  stirring?: boolean;
}

/** What there is to wait for before a print, besides its time. */
export interface LaterWarmth {
  from: number;
  to: number;
  heats: boolean;
}

export interface BeforePrint {
  question: WarmthQuestion | null;
  /** Null for nothing; not said by an older server. */
  later?: LaterWarmth | null;
  /** Whether the resin can be stirred first, and for how many minutes it is
   * unless told otherwise, 0 if it is not. The rest is not said by an older
   * server. */
  stir?: {
    minutes: number;
    /** For how many minutes when it is, by the settings; 0 for never. */
    setting_minutes?: number;
    /** For how long it has stood, null if that is not known. */
    rested_secs?: number | null;
  } | null;
}

export interface PrintWaits {
  waiting: {
    id: string;
    file: string;
    temperature: { degrees: number; unit: string } | null;
    from: number;
    to: number;
    /** When it is given up, in seconds since 1970. */
    ends_at: number;
    /** When it starts, for it to be over when it was asked; null where it
     * starts as soon as it is warm enough. Not said by an older server. */
    starts_at?: number | null;
    /** Whether it is to be warm enough as well, and whether the heater is
     * still to come on for that. */
    warms?: boolean;
    will_heat?: boolean;
    heats: boolean;
    /** Seconds until it starts if it stays warm; null while it is not. */
    steady_in: number | null;
    /** For how many minutes the resin is stirred before, and whether it is
     * being so. */
    stir?: number | null;
    stirring?: boolean;
  } | null;
  /** The file on its way to a printer that prints from its own memory. */
  sending?: { id: string; file: string; sent: number; size: number };
  /** How the last wait ended, until that is read. */
  ended: {
    id: string;
    file: string;
    why: NotStartedBecause;
    heater_left_on: boolean;
  } | null;
}

/** The link to Home Assistant, but for its token, which is never told. */
export interface HomeAssistantLink {
  enabled: boolean;
  address: string;
  token_set: boolean;
  notify: string;
  script: string;
  sensor: string;
  heater: string;
  heater_timer: string;
  heat_on_file: boolean;
  heat_wait_minutes: number;
  wait_warm: boolean;
  warm_from: number;
  warm_to: number;
  warm_minutes: number;
  fan: string;
  fan_timer: string;
  fan_minutes: number;
  light: string;
  light_follows: boolean;
  light_resin: boolean;
  /** Without that, Meepearl does not know how prints go. */
  prints_followed: boolean;
  /** How the last thing sent went, in seconds since 1970. */
  last: { at: number; problem: HomeAssistantProblem | null } | null;
  /** What the printer has of its own. */
  built_in: EquipmentKind[];
}

export interface HomeAssistantTrial {
  problem: HomeAssistantProblem | null;
  /** What the sensor said, where one is named. */
  temperature: { degrees: number; unit: string } | null;
}

export interface HomeAssistantChanges {
  enabled: boolean;
  address: string;
  token: string;
  notify: string;
  script: string;
  sensor: string;
  heater: string;
  heater_timer: string;
  heat_on_file: boolean;
  heat_wait_minutes: number;
  wait_warm: boolean;
  warm_from: number;
  warm_to: number;
  warm_minutes: number;
  fan: string;
  fan_timer: string;
  fan_minutes: number;
  light: string;
  light_follows: boolean;
  light_resin: boolean;
  language: string;
}

export type CameraProblem =
  | "unreachable"
  | "no_answer"
  | "certificate"
  | "not_secured"
  | "refused"
  | "too_large"
  | "not_a_picture"
  | "no_tool"
  | "no_camera"
  | "failed";

/** A camera, and when the picture there is of it was taken. */
export interface CameraNow {
  id: string;
  name: string;
  /** In seconds since 1970; null while there is no picture. */
  taken_at: number | null;
  problem: CameraProblem | null;
}

/** A camera on the ribbon connector, or a picture another device gives. */
export type CameraGiven =
  | { name: string; kind: "network"; address: string }
  | { name: string; kind: "ribbon"; number: number; upside_down: boolean };

export interface CameraSettings {
  /** The address is without what follows "?", which can be a password. */
  cameras: (
    | {
        id: string;
        name: string;
        kind: "network";
        address: string;
        address_cut: boolean;
      }
    | {
        id: string;
        name: string;
        kind: "ribbon";
        number: number;
        upside_down: boolean;
      }
  )[];
  most: number;
}

export type TimelapseProblem =
  CameraProblem | "no_room" | "no_video_tool" | "no_video";

export interface TimelapseSettings {
  /** The id of the camera that takes the pictures; null for no timelapse. */
  camera: string | null;
  /** How long the video of a print is to be. */
  secs: number;
  shortest_secs: number;
  longest_secs: number;
  /** Whether the program that makes the videos is there. */
  can_be_made: boolean;
  /** Without that no print is seen to begin or end. */
  prints_followed: boolean;
  problem: TimelapseProblem | null;
}

/** What keeps a print from being watched by the camera. */
export type NotWatched =
  | CameraProblem
  | "no_video_tool"
  | "late"
  | "low"
  | "no_height"
  | "no_lift"
  | "layers"
  | "short"
  | "not_read"
  | "dark"
  | "changed";

export interface GrowthSettings {
  /** The id of the camera that watches the prints; null for none. */
  camera: string | null;
  /** Whether the program that reads the pictures is there. */
  can_be_made: boolean;
  /** Without that no print is seen to begin or end. */
  prints_followed: boolean;
  /** Whether the print under way is compared with its first picture. */
  watching: boolean;
  why_not: NotWatched | null;
}

// Who is told when the server says that this page is not signed in, or
// when where it stands may have changed.
const signedOutListeners = new Set<() => void>();

// The key of the page: given by signing in, sent with every request.
// The session's cookie is not enough to be let in, because the browser
// sends it to the page of every program on the same computer; the key
// is kept where only pages of this very address can read.
const PAGE_KEY = "meepearl-page-key";
let pageKey: string | null | undefined;

function getPageKey(): string | null {
  // What is kept comes first: another tab may have been given a newer
  // one. Where nothing is kept, it lasts as long as the page.
  const kept = remembered(PAGE_KEY);
  if (kept !== null) pageKey = kept;
  return pageKey ?? null;
}

function setPageKey(key: string) {
  pageKey = key;
  remember(PAGE_KEY, key);
}

// Another tab of the browser was given a key, or forgot its own: this
// one asks again where it stands. A tab waiting on the form then enters
// by itself.
if (typeof window !== "undefined") {
  window.addEventListener("storage", (event) => {
    if (event.key === PAGE_KEY) {
      signedOutListeners.forEach((listener) => listener());
    }
  });
}

/** Forget the key of the page: on signing out. */
export function forgetPageKey() {
  pageKey = null;
  forget(PAGE_KEY);
}

// The token asked for again since the page was loaded, if any.
let renewedCsrfToken: string | null = null;

function getCsrfToken(): string | null {
  if (renewedCsrfToken) return renewedCsrfToken;
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta?.getAttribute("content") ?? null;
}

/**
 * Ask for a new token. The one the page was loaded with stops being taken
 * when Meepearl restarts or the browser ends its session, which a page left
 * open on a long print can live through.
 */
async function renewCsrfToken(): Promise<boolean> {
  try {
    const res = await fetch("/api/csrf_token");
    if (!res.ok) return false;
    const body = await res.json();
    if (body && typeof body.csrf_token === "string") {
      renewedCsrfToken = body.csrf_token;
      return true;
    }
  } catch {
    // Meepearl cannot be reached: the first answer is the one to show.
  }
  return false;
}

async function tokenWasRefused(res: Response): Promise<boolean> {
  if (res.status !== 400) return false;
  try {
    // A copy is read: the answer itself is still to be shown.
    const body = await res.clone().json();
    return body?.code === "token_refused";
  } catch {
    return false;
  }
}

/**
 * Send a request with the page's token. If the token is refused as out of
 * date, get a new one and send the request again, once.
 */
async function fetchWithToken(
  url: string,
  options: RequestInit = {},
): Promise<Response> {
  const send = () => {
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };
    const csrf = getCsrfToken();
    if (csrf) headers["X-CSRFToken"] = csrf;
    const key = getPageKey();
    if (key) headers["X-Meepearl-Key"] = key;
    return fetch(url, { ...options, headers });
  };
  const res = await send();
  if ((await tokenWasRefused(res)) && (await renewCsrfToken())) {
    return send();
  }
  return res;
}

/**
 * A request the server answered with an error.
 *
 * `message` is the explanation the server gave when it gave one, written to
 * be shown to the user as is. `code` tells apart the cases a screen may want
 * to handle differently, such as `file_in_use` and `printer_not_answering`.
 * `canBeOverridden` is true when repeating the request with
 * `ignoreUnreachablePrinter` can go through: the printer sent nothing back,
 * and the user may know that it is simply switched off.
 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly code?: string,
    readonly title?: string,
    readonly canBeOverridden: boolean = false,
    /** Whole seconds the server asks to wait, from `Retry-After`. */
    readonly retryAfter?: number,
    /** Which part of what was sent is refused, where the server says so. */
    readonly field?: string,
    /** What is to be decided before the print is started. */
    readonly question?: WarmthQuestion,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * The `Retry-After` of an answer, in whole seconds: digits only, above
 * zero and no more than a day. A date, zero, a negative or a fraction is
 * not what the server sends, and is left out.
 */
function retryAfterOf(res: Response): number | undefined {
  const value = res.headers?.get?.("Retry-After")?.trim();
  if (!value || !/^\d+$/.test(value)) return undefined;
  const seconds = Number(value);
  return seconds > 0 && seconds <= 86_400 ? seconds : undefined;
}

/**
 * Build the error for a failed response. The server describes some failures
 * in a JSON body; when it does not, `fallback` is used.
 */
async function errorFrom(res: Response, fallback: string): Promise<ApiError> {
  try {
    const body = await res.json();
    // Refused for being asked in the clear: the page moves to HTTPS.
    followToHttps(body);
    if (body && typeof body.description === "string") {
      return new ApiError(
        res.status,
        body.description,
        body.code,
        body.title,
        body.can_be_overridden === true,
        retryAfterOf(res),
        typeof body.field === "string" ? body.field : undefined,
        typeof body.heats === "boolean" ? body : undefined,
      );
    }
  } catch {
    // No JSON body: an error page, or nothing at all.
  }
  if (res.status === 413) {
    // Past the limit the web server answers before Meepearl does, in plain
    // text.
    return new ApiError(
      413,
      "This file is larger than Meepearl accepts.",
      "file_too_large",
    );
  }
  return new ApiError(
    res.status,
    fallback,
    undefined,
    undefined,
    false,
    retryAfterOf(res),
  );
}

/**
 * Send a form with a file in it, telling how much has gone as it goes.
 *
 * Not with `fetch`, which cannot tell: files are hundreds of megabytes,
 * and minutes long over a slow link.
 */
/**
 * How long the answer is waited for once the whole file has gone: the
 * server then copies it into place and writes it out, which takes the
 * longer the larger it is. Five minutes, and a second for every two
 * megabytes.
 */
function answerWait(size: number): number {
  return 5 * 60_000 + (size / (2 * 1024 * 1024)) * 1000;
}

function sendFile(
  url: string,
  body: FormData,
  size: number,
  onProgress?: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<Response> {
  return new Promise((resolve, reject) => {
    // Given up by the reader: not something that went wrong.
    const givenUp = () => new ApiError(0, "Upload cancelled.", "cancelled");
    if (signal?.aborted) {
      reject(givenUp());
      return;
    }
    const request = new XMLHttpRequest();
    // Once the whole file has gone the server stores it whatever the
    // browser does: giving up then would only drop the answer, and leave
    // the page saying that a file which is there was not sent.
    let allSent = false;
    signal?.addEventListener(
      "abort",
      () => {
        if (!allSent) request.abort();
      },
      { once: true },
    );
    // Given up by the reader, unless it is the wait for the answer that
    // ran out.
    let unanswered = false;
    request.onabort = () =>
      reject(
        unanswered
          ? new ApiError(
              0,
              "Meepearl did not answer after the file was sent. Look at the list: the file may be there.",
              "upload_unanswered",
            )
          : givenUp(),
      );
    request.open("POST", url);
    const csrf = getCsrfToken();
    if (csrf) request.setRequestHeader("X-CSRFToken", csrf);
    const key = getPageKey();
    if (key) request.setRequestHeader("X-Meepearl-Key", key);
    request.upload.onprogress = (event) => {
      if (onProgress && event.lengthComputable && event.total > 0) {
        // Short of all of it, which only `onload` below can tell.
        onProgress(Math.min(event.loaded / event.total, 0.999));
      }
    };
    request.upload.onload = () => {
      allSent = true;
      onProgress?.(1);
      // The server has it to check, copy and write out, which takes a
      // while on a small computer; but not for ever. Without an end the
      // page would show the upload, and take no other, until reloaded.
      const wait = setTimeout(() => {
        unanswered = true;
        request.abort();
      }, answerWait(size));
      request.onloadend = () => clearTimeout(wait);
    };
    request.onload = () => {
      // An answer without content cannot carry any: 204, 304.
      const empty = request.status === 204 || request.status === 304;
      try {
        resolve(
          new Response(empty ? null : request.responseText, {
            status: request.status,
            statusText: request.statusText,
          }),
        );
      } catch {
        // An answer no page can be made of: said, rather than left to
        // show the upload as under way for ever.
        reject(
          new ApiError(request.status, `Upload failed: ${request.status}`),
        );
      }
    };
    request.onerror = () => reject(unreachable());
    request.send(body);
  });
}

/**
 * For changing an existing file. Set once the user, told that the printer
 * does not answer, has confirmed that it is switched off.
 */
export interface FileChangeOptions {
  ignoreUnreachablePrinter?: boolean;
}

/** No answer at all: Meepearl is off, or the network between is down. */
function unreachable(): ApiError {
  // What a browser throws then is in its own words, and its own language.
  return new ApiError(0, "Meepearl cannot be reached.", "network");
}

/**
 * Be told when the server answers that this page is not signed in: its
 * session ended, or the password was changed or cleared from elsewhere.
 * Returns what stops the telling.
 */
export function onSignedOut(listener: () => void): () => void {
  signedOutListeners.add(listener);
  return () => {
    signedOutListeners.delete(listener);
  };
}

/** The same error, after telling whoever listens if it is being signed out. */
function noted(error: ApiError): ApiError {
  if (
    (error.status === 401 &&
      (error.code === "login_required" || error.code === "password_not_set")) ||
    // What Meepearl keeps went out of reach under a page that is open:
    // it is shut, which is not "cannot be reached".
    (error.status === 503 && error.code === "state_unavailable")
  ) {
    signedOutListeners.forEach((listener) => listener());
  }
  return error;
}

async function answerTo(
  url: string,
  options: RequestInit = {},
): Promise<Response> {
  let res: Response;
  try {
    res = await fetchWithToken(url, options);
  } catch {
    throw unreachable();
  }
  if (!res.ok) {
    throw noted(
      await errorFrom(res, `API error: ${res.status} ${res.statusText}`),
    );
  }
  return res;
}

async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  return (await answerTo(url, options)).json();
}

/** Send an object as JSON. */
function post<T>(url: string, body?: unknown): Promise<T> {
  return apiFetch<T>(url, {
    method: "POST",
    ...(body === undefined
      ? {}
      : {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }),
  });
}

/**
 * Send what signs in. The answer carries the token of the new session:
 * the one the page held went with the session it had.
 */
/** What was tried since the visit before the one that begins. */
export interface Tried {
  /** Wrong passwords. */
  passwords: number;
  /** The right password with a wrong one-time code: it is known. */
  codes: number;
  /** The wrong passwords counted are all Meepearl remembers, of more. */
  orMore?: boolean;
}

const count = (given: unknown) =>
  typeof given === "number" && given > 0 ? given : 0;

async function signedInBy(url: string, body?: unknown): Promise<Tried> {
  const answer = await post<{
    csrf_token?: string;
    page_key?: string;
    wrong_since_last_visit?: number;
    wrong_codes_since_last_visit?: number;
    wrong_since_last_visit_or_more?: boolean;
  }>(url, body);
  if (typeof answer?.csrf_token === "string") {
    renewedCsrfToken = answer.csrf_token;
  }
  if (typeof answer?.page_key === "string") setPageKey(answer.page_key);
  return {
    passwords: count(answer?.wrong_since_last_visit),
    codes: count(answer?.wrong_codes_since_last_visit),
    orMore: answer?.wrong_since_last_visit_or_more === true,
  };
}

/** An access key as Meepearl lists it; times in seconds since 1970. */
export interface Passkey {
  id: string;
  name: string;
  created: number;
  last_used: number | null;
}

export interface PasskeysAnswer {
  /** The installation has a public name: access keys need one. */
  possible: boolean;
  /** This page is open at that name over HTTPS: a key can be made here. */
  usable_here: boolean;
  public_name: string | null;
  /** Where to open the page to add a key: https, with its port, no path. */
  address: string | null;
  keys: Passkey[];
  /** From the Internet, only an access key signs in. */
  only_from_internet: boolean;
  /** The most keys kept: what the server says, 10 from one that does not. */
  most: number;
  /** The longest name of a key, in characters: 40 likewise. */
  name_at_most: number;
}

const MOST_KEYS = 10;
const NAME_AT_MOST = 40;

/** A limit the server says, or the one an older server had. */
function limit(said: unknown, before: number): number {
  return typeof said === "number" && Number.isInteger(said) && said > 0
    ? said
    : before;
}

/** An address Meepearl is reached at over HTTPS, as an origin and no more. */
function httpsAddress(address: unknown): string | null {
  if (typeof address !== "string" || !address.startsWith("https://")) {
    return null;
  }
  // Nothing after the host and port: a link is made by adding to it.
  if (/[?#]/.test(address) || address.endsWith("/")) return null;
  try {
    const url = new URL(address);
    // Only as a browser writes it itself: nothing to tidy, nothing odd.
    return url.protocol === "https:" && url.origin === address ? address : null;
  } catch {
    return null;
  }
}

function passkeyList(keys: unknown): Passkey[] {
  if (!Array.isArray(keys)) return [];
  return keys.filter(
    (key): key is Passkey =>
      typeof key?.id === "string" && typeof key?.name === "string",
  );
}

/** The list of keys as Meepearl gave it, read only for what it is. */
function passkeysRead(answer: PasskeysAnswer | undefined): PasskeysAnswer {
  return {
    possible: answer?.possible === true,
    usable_here: answer?.usable_here === true,
    public_name:
      typeof answer?.public_name === "string" ? answer.public_name : null,
    address: httpsAddress(answer?.address),
    keys: passkeyList(answer?.keys),
    only_from_internet: answer?.only_from_internet === true,
    most: limit(answer?.most, MOST_KEYS),
    name_at_most: limit(answer?.name_at_most, NAME_AT_MOST),
  };
}

/** Whether the public name is ready for access keys. */
export interface PublicName {
  name: string | null;
  /** Where the page is at that name with no router in between. */
  at_home: string | null;
  /** Where the name leads; null when that is not known. */
  leads: "here" | "elsewhere" | "nowhere" | null;
  /** The address the name should lead to at home. */
  this_computer: string | null;
  /** What a browser would make of the certificate. */
  certificate: "trusted" | "untrusted" | "unreachable" | null;
  certificate_ends: number | null;
}

/** What is left of a drive: bytes. */
export interface Room {
  free_bytes: number;
  total_bytes: number;
}

/**
 * What Meepearl knows of the printer and the computer, as the server gives
 * it. A part that could not be read is null.
 */
export interface Diagnostics {
  meepearl: { version: string | null } | null;
  computer: {
    model: string | null;
    system: string | null;
    kernel: string | null;
    python: string;
    /** Null where the computer does not say. */
    under_voltage: boolean | null;
  } | null;
  printer: {
    port: string;
    baudrate: number;
    port_state: "open" | "missing" | "failed" | "not_opened" | "network";
    /** The class and number of what stopped the port from opening. */
    port_error: string | null;
    /** What the printer was last seen doing; null if not known. */
    state: string | null;
    state_age_secs: number | null;
    /** True when the last answer showed, with the print counters, that nothing is printing. */
    idle_confirmed: boolean;
    firmware: string | null;
  } | null;
  room: { files: Room | null; spool: Room | null };
  /** The latest first. */
  exchanges: {
    /** Seconds since 1970. */
    at: number;
    command: string;
    answer: string;
    ms: number;
    /** "answered", "silent", "sent" or "port_error:<Class>". */
    outcome: string;
  }[];
  /** The latest first. */
  problems: {
    at: number;
    level: string;
    where: string;
    what: string;
    error: string | null;
  }[];
  problems_since_start: number;
}

export interface SignInJournal {
  /** The latest first. */
  entries: {
    /** Seconds since 1970. */
    at: number;
    what: string;
    from: string;
    internet: boolean;
    /** How many, one after the other, this line stands for. */
    count?: number;
  }[];
  /** Wrong passwords sent between the last sign-in and the one before. */
  wrong_since_last_visit: number;
  /** The right password sent with a wrong one-time code, meanwhile. */
  wrong_codes_since_last_visit: number;
  /** The wrong passwords counted are all Meepearl remembers, of more. */
  wrong_since_last_visit_or_more?: boolean;
}

/** Send something in JSON, for an answer in JSON. */
function postJson<T>(url: string, body: unknown): Promise<T> {
  return apiFetch<T>(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** The update of Meepearl: where it is, or how the last one ended. */
export interface Updates {
  possible: boolean;
  under_way: boolean;
  phase: string | null;
  version: string | null;
}

/** Parts of a backup of which something, left out of it, is to be typed. */
export type ToTypeAgain =
  "settings" | "home_assistant" | "mqtt" | "robots" | "cameras";

export interface Restored {
  to_type_again: ToTypeAgain[];
  /** Whether Meepearl starts again by itself: else, by hand. */
  restarts: boolean;
}

export const api = {
  async authState(): Promise<AuthState> {
    const answer = await apiFetch<AuthState>("/api/auth/state");
    // Only what it should be: taken as it comes, an answer from
    // something else than Meepearl could open the page.
    if (
      !answer ||
      typeof answer.password_set !== "boolean" ||
      typeof answer.signed_in !== "boolean"
    ) {
      throw new ApiError(502, "Meepearl's answer could not be read.");
    }
    return answer;
  },

  /** Choose the password, when there is none yet. Signs in. */
  async choosePassword(password: string): Promise<void> {
    await signedInBy("/api/auth/setup", { password });
  },

  /** With the one-time code, from the Internet. */
  async signIn(password: string, code?: string): Promise<Tried> {
    return signedInBy(
      "/api/auth/login",
      code === undefined ? { password } : { password, code },
    );
  },

  async signOut(): Promise<void> {
    // The answer carries a token for what comes next: signing in again.
    try {
      await signedInBy("/api/auth/logout", undefined);
    } catch (failure) {
      // Signed out all the same: the cookie is gone, only keeping it failed.
      if (
        failure instanceof ApiError &&
        failure.code === "signed_out_not_kept"
      ) {
        forgetPageKey();
      }
      throw failure;
    }
    forgetPageKey();
  },

  /** Replace the password. Every other page is signed out. */
  async changePassword(current: string, next: string): Promise<void> {
    await signedInBy("/api/auth/password", { current, new: next });
  },

  /** The last sign-ins and attempts Meepearl remembers. */
  async journal(): Promise<SignInJournal> {
    const answer = await apiFetch<SignInJournal>("/api/auth/journal");
    return {
      entries: Array.isArray(answer?.entries) ? answer.entries : [],
      wrong_since_last_visit: count(answer?.wrong_since_last_visit),
      wrong_codes_since_last_visit: count(answer?.wrong_codes_since_last_visit),
      wrong_since_last_visit_or_more:
        answer?.wrong_since_last_visit_or_more === true,
    };
  },

  /** What Meepearl knows of the printer and the computer. */
  async diagnostics(): Promise<Diagnostics> {
    const answer = await apiFetch<Partial<Diagnostics>>("/api/diagnostics");
    const room = answer?.room;
    return {
      meepearl: answer?.meepearl ?? null,
      computer: answer?.computer ?? null,
      printer: answer?.printer ?? null,
      room: { files: room?.files ?? null, spool: room?.spool ?? null },
      exchanges: Array.isArray(answer?.exchanges) ? answer.exchanges : [],
      problems: Array.isArray(answer?.problems) ? answer.problems : [],
      problems_since_start: count(answer?.problems_since_start),
    };
  },

  /** Whether the public name is ready for them. */
  async publicName(): Promise<PublicName> {
    const answer = await apiFetch<PublicName>("/api/auth/passkeys/name");
    return { ...answer, at_home: httpsAddress(answer?.at_home) };
  },

  /** The access keys, and whether one can be made from here. */
  async passkeys(): Promise<PasskeysAnswer> {
    return passkeysRead(await apiFetch<PasskeysAnswer>("/api/auth/passkeys"));
  },

  /** What the browser is asked to sign, to sign in with a key. */
  async startKeySignIn(): Promise<RequestOptions> {
    return post("/api/auth/passkeys/signin/start", {});
  },

  /** What the device signed. Signs in, as the password does. */
  async finishKeySignIn(body: AssertionBody): Promise<Tried> {
    return signedInBy("/api/auth/passkeys/signin/finish", body);
  },

  /** Take only access keys from the Internet, or the password again. */
  async setKeysOnly(current: string, on: boolean): Promise<PasskeysAnswer> {
    return passkeysRead(
      await post<PasskeysAnswer>("/api/auth/passkeys/only", { current, on }),
    );
  },

  /** What the browser needs to make a key: ids and challenge as text. */
  async startPasskey(current: string, name?: string): Promise<CreationOptions> {
    return post(
      "/api/auth/passkeys/start",
      name === undefined ? { current } : { current, name },
    );
  },

  /** What the browser made, as base64url text; the keys now held. */
  async finishPasskey(client: string, attestation: string): Promise<Passkey[]> {
    const answer = await post<{ keys?: unknown }>("/api/auth/passkeys/finish", {
      client,
      attestation,
    });
    return passkeyList(answer?.keys);
  },

  async removePasskey(current: string, id: string): Promise<Passkey[]> {
    const answer = await post<{ keys?: unknown }>("/api/auth/passkeys/remove", {
      current,
      id,
    });
    return passkeyList(answer?.keys);
  },

  /** A key for a phone to take in; in force once confirmed. */
  async startCode(current?: string): Promise<{ secret: string; uri: string }> {
    // With the password, where a code is in force already.
    return post(
      "/api/auth/code/start",
      current === undefined ? undefined : { current },
    );
  },

  async confirmCode(code: string): Promise<void> {
    await post("/api/auth/code/confirm", { code });
  },

  async removeCode(current: string): Promise<void> {
    await post("/api/auth/code/remove", { current });
  },

  async profiles(): Promise<PrinterProfiles> {
    return apiFetch("/api/profiles");
  },

  async upkeep(): Promise<Upkeep> {
    return apiFetch("/api/upkeep");
  },

  async noteUpkeep(
    part: UpkeepPart["id"],
    change: UpkeepChange,
  ): Promise<Upkeep> {
    return postJson(`/api/upkeep/${part}`, change);
  },

  async resins(): Promise<Resins> {
    return apiFetch("/api/resins");
  },

  /** Add one, or give another colour to the one of that name. */
  async addResin(name: string, colour: string): Promise<Resins> {
    return postJson("/api/resins", { name, colour });
  },

  async removeResin(name: string): Promise<Resins> {
    return postJson("/api/resins/remove", { name });
  },

  /** Say which one is in the vat; null for one that is not said. */
  async resinInVat(name: string | null): Promise<Resins> {
    return postJson("/api/resins/in_vat", { name });
  },

  /** Add a model, or put it in the place of the one that `was` there. What
   * is wrong with it is for the server to say: it may be sent unfinished. */
  async addProfile(
    profile: Omit<PrinterProfile, "vat_ml"> & { vat_ml?: number | string },
    was: PrinterProfile | null,
  ): Promise<PrinterProfiles & { profile: PrinterProfile }> {
    return apiFetch("/api/profiles/added", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        profile,
        was: was && { brand: was.brand, model: was.model },
      }),
    });
  },

  async removeProfile({
    brand,
    model,
  }: PrinterProfile): Promise<PrinterProfiles> {
    return apiFetch("/api/profiles/added/remove", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ brand, model }),
    });
  },

  /** The profile in a file. Nothing is changed. */
  async readProfile(file: Blob): Promise<{ profile: PrinterProfile }> {
    return apiFetch("/api/profiles/read", {
      method: "POST",
      headers: { "Content-Type": "application/toml" },
      // A little more than a profile may have is enough to be told so.
      body: file.slice(0, 10_000),
    });
  },

  /** The profile in use, as a file, and the name it is to have. */
  async exportProfile(): Promise<{ content: Blob; name: string }> {
    const answer = await answerTo("/api/profiles/chosen.toml");
    const given = answer.headers.get("Content-Disposition") ?? "";
    const name = /filename="([a-z0-9.-]+)"/.exec(given)?.[1];
    return { content: await answer.blob(), name: name ?? "printer.toml" };
  },

  async settings(): Promise<SettingsResponse> {
    return apiFetch<SettingsResponse>("/api/settings");
  },

  async saveSettings(
    changes: Partial<Settings> | { printer_link: NewPrinterLink },
  ): Promise<SettingsResponse> {
    return post<SettingsResponse>("/api/settings", changes);
  },

  async homeAssistant(): Promise<HomeAssistantLink> {
    return apiFetch<HomeAssistantLink>("/api/home_assistant");
  },

  async saveHomeAssistant(
    changes: Partial<HomeAssistantChanges>,
  ): Promise<HomeAssistantLink> {
    return post<HomeAssistantLink>("/api/home_assistant", changes);
  },

  async tryHomeAssistant(): Promise<HomeAssistantTrial> {
    return post("/api/home_assistant/test");
  },

  async plate(): Promise<PlateLook> {
    return apiFetch<PlateLook>("/api/plate");
  },

  async movePlate(
    what: PlateWork,
    minutes: number,
    empty: boolean,
    heat: boolean,
    /** Down to the film, by somebody who saw that nothing hard is there. */
    touch = false,
  ): Promise<PlateLook> {
    return postJson("/api/plate", {
      what,
      minutes,
      plate_empty: empty,
      heat,
      ...(touch && { touch_film: true, vat_checked: true }),
    });
  },

  /** Stop the plate, or no longer say why it stopped. */
  async stopPlate(id: string): Promise<PlateLook> {
    return postJson("/api/plate/stop", { id });
  },

  async robots(): Promise<RobotsLook> {
    return apiFetch<RobotsLook>("/api/robots");
  },

  async askRobot(id: string): Promise<RobotsLook> {
    return postJson("/api/robots", { id });
  },

  /** Somebody went to see it, or read why it was asked for nothing. */
  async robotSeen(id: string): Promise<RobotsLook> {
    return postJson("/api/robots/seen", { id });
  },

  async robotSettings(): Promise<RobotSettings> {
    return apiFetch<RobotSettings>("/api/robots/settings");
  },

  /** Refused if there are others by now than *insteadOf*. */
  async saveRobots(
    robots: RobotToKeep[],
    insteadOf: Robot[],
  ): Promise<RobotSettings> {
    return postJson("/api/robots/settings", { robots, instead_of: insteadOf });
  },

  async homeKit(): Promise<HomeKitLink> {
    return apiFetch<HomeKitLink>("/api/homekit");
  },

  /** The names it has in Home are in *language*. */
  async saveHomeKit(enabled: boolean, language: string): Promise<HomeKitLink> {
    return post<HomeKitLink>("/api/homekit", { enabled, language });
  },

  async apps(): Promise<AppsAnswer> {
    return apiFetch<AppsAnswer>("/api/apps");
  },

  async switchApps(enabled: boolean): Promise<AppsAnswer> {
    return post<AppsAnswer>("/api/apps", { enabled });
  },

  async answerApp(id: string, allow: boolean): Promise<AppsAnswer> {
    return post<AppsAnswer>("/api/apps/answer", { id, allow });
  },

  /** The key is told in this answer, and never again. */
  async makeAppKey(name: string): Promise<AppsAnswer & { key: string }> {
    return post<AppsAnswer & { key: string }>("/api/apps/keys", { name });
  },

  async removeAppKey(id: string): Promise<AppsAnswer> {
    return post<AppsAnswer>("/api/apps/keys/remove", { id });
  },

  async mqtt(): Promise<MqttLink> {
    return apiFetch<MqttLink>("/api/mqtt");
  },

  async saveMqtt(
    changes: Partial<
      Omit<MqttLink, "password_set" | "prints_followed" | "last"> & {
        password: string;
      }
    >,
  ): Promise<MqttLink> {
    return post<MqttLink>("/api/mqtt", changes);
  },

  async tryMqtt(): Promise<{ problem: string | null }> {
    return post("/api/mqtt/test");
  },

  /** The heater, the fan and the light, as Home Assistant says they are. */
  async equipment(): Promise<EquipmentNow> {
    return apiFetch<EquipmentNow>("/api/equipment");
  },

  async switchEquipment(
    kind: EquipmentKind,
    on: boolean,
    confirmed: boolean,
  ): Promise<EquipmentAnswer> {
    return post<EquipmentAnswer>(`/api/equipment/${kind}`, { on, confirmed });
  },

  /** Asking has Meepearl take the pictures that are due. */
  async cameras(): Promise<{ cameras: CameraNow[] }> {
    return apiFetch("/api/cameras");
  },

  async cameraPicture(id: string): Promise<Blob> {
    const url = `/api/cameras/${encodeURIComponent(id)}/picture`;
    return (await answerTo(url)).blob();
  },

  async cameraSettings(): Promise<CameraSettings> {
    return apiFetch<CameraSettings>("/api/cameras/settings");
  },

  async addCamera(camera: CameraGiven): Promise<CameraSettings> {
    return post<CameraSettings>("/api/cameras/settings", camera);
  },

  async removeCamera(id: string): Promise<CameraSettings> {
    return post<CameraSettings>("/api/cameras/settings/remove", { id });
  },

  async timelapse(): Promise<TimelapseSettings> {
    return apiFetch<TimelapseSettings>("/api/cameras/settings/timelapse");
  },

  async saveTimelapse(
    wanted: Pick<TimelapseSettings, "camera" | "secs">,
  ): Promise<TimelapseSettings> {
    return post<TimelapseSettings>("/api/cameras/settings/timelapse", wanted);
  },

  async growth(): Promise<GrowthSettings> {
    return apiFetch<GrowthSettings>("/api/cameras/settings/growth");
  },

  async saveGrowth(camera: string | null): Promise<GrowthSettings> {
    return post<GrowthSettings>("/api/cameras/settings/growth", { camera });
  },

  async timelapseVideo(id: string): Promise<Blob> {
    const url = `/api/history/${encodeURIComponent(id)}/timelapse`;
    return (await answerTo(url)).blob();
  },

  async restart(): Promise<void> {
    await post("/api/restart");
  },

  /** All that is set, but what is secret, as a file. */
  async backup(): Promise<Blob> {
    return (await answerTo("/api/backup")).blob();
  },

  /** Put back what a file made by `backup` holds: all of it, or nothing. */
  async restore(backup: string): Promise<Restored> {
    return apiFetch<Restored>("/api/backup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: backup,
    });
  },

  async printStatus(): Promise<PrintStatusResponse> {
    return apiFetch<PrintStatusResponse>("/api/print_status");
  },

  /** The last print, or null when there is none or it has not ended yet. */
  async lastPrint(): Promise<LastPrint | null> {
    const answer = await apiFetch<LastPrintResponse>("/api/last_print");
    return answer?.last_print ?? null;
  },

  /** The prints that have ended, and what they add up to. */
  async printHistory(): Promise<PrintHistory> {
    return apiFetch<PrintHistory>("/api/history");
  },

  /** The files printed before that are still there, the last one first. */
  async printedFiles(limit?: number): Promise<{ files: PrintedFile[] }> {
    return apiFetch<{ files: PrintedFile[] }>(
      "/api/printed_files" + (limit === undefined ? "" : `?limit=${limit}`),
    );
  },

  async tidying(): Promise<Tidying> {
    return apiFetch<Tidying>("/api/tidying");
  },

  /** The file received last that waits to be printed; null if none does. */
  async receivedFile(): Promise<{ file: FileEntry | null }> {
    return apiFetch<{ file: FileEntry | null }>("/api/received_file");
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

  /** The same for one of a list: not made while something is printing. */
  thumbnailUrl(filename: string, version: number): string {
    return `${api.filePreviewUrl(filename, version)}&while_printing=0`;
  },

  /** What one layer of a file lights; the first is number 1. */
  async layerPicture(filename: string, layer: number): Promise<Blob> {
    const query = `filename=${encodeURIComponent(filename)}&layer=${layer}`;
    return (await answerTo(`/api/layer_picture?${query}`)).blob();
  },

  async uploadFile(
    file: File,
    path: string = ".",
    options: FileChangeOptions = {},
    onProgress?: (fraction: number) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const formData = new FormData();
    formData.append("file", file);
    const q = new URLSearchParams({ path });
    if (options.ignoreUnreachablePrinter) {
      q.set("ignore_unreachable_printer", "1");
    }
    const url = `/api/upload_file?${q.toString()}`;
    // A file refused for its token has been sent whole by then, and would
    // be sent whole again: make sure of the token first.
    await renewCsrfToken();
    let res = await sendFile(url, formData, file.size, onProgress, signal);
    if ((await tokenWasRefused(res)) && (await renewCsrfToken())) {
      res = await sendFile(url, formData, file.size, onProgress, signal);
    }
    if (!res.ok) {
      throw noted(await errorFrom(res, `Upload failed: ${res.status}`));
    }
  },

  async deleteFile(
    filename: string,
    options: FileChangeOptions & { version?: string } = {},
  ): Promise<void> {
    const q = new URLSearchParams({ filename });
    if (options.version) q.set("version", options.version);
    if (options.ignoreUnreachablePrinter) {
      q.set("ignore_unreachable_printer", "1");
    }
    await apiFetch(`/api/delete_file?${q.toString()}`, { method: "POST" });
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

  /** The folders a file can be put in, besides the top one. */
  async folders(): Promise<{ folders: string[] }> {
    return apiFetch<{ folders: string[] }>("/api/folders");
  },

  /** Give a file or a folder another name or place; says where it is now. */
  async move(
    path: string,
    to: { name: string; folder: string },
    options: FileChangeOptions = {},
  ): Promise<{ path: string }> {
    const q = new URLSearchParams({ path, ...to });
    if (options.ignoreUnreachablePrinter) {
      q.set("ignore_unreachable_printer", "1");
    }
    return apiFetch<{ path: string }>(`/api/move?${q.toString()}`, {
      method: "POST",
    });
  },

  async waiting(): Promise<PrintWaits> {
    return apiFetch<PrintWaits>("/api/waiting");
  },

  /** What was said of the supply during the print *id* was read. */
  async supplySeen(id: string): Promise<void> {
    await postJson("/api/supply/seen", { id });
  },

  /** What was said of the print *id* that no longer grows was read. */
  async growthSeen(id: string): Promise<void> {
    await postJson("/api/growth/seen", { id });
  },

  /** Give up a print that waits, or stop saying how it ended. */
  async cancelWaiting(id: string): Promise<void> {
    await postJson("/api/waiting/cancel", { id });
  },

  /** What would be asked if a print were started now, and what one that
   * starts at a given time would wait for as well. */
  async beforePrint(): Promise<BeforePrint> {
    return apiFetch("/api/waiting/question");
  },

  /** Start a print that waits, without waiting any longer. */
  async startWaiting(id: string, filename: string): Promise<Started | void> {
    const q = new URLSearchParams({ filename, warmth: "ignore", waiting: id });
    return apiFetch<Started>(
      `/api/printer/command/start_print?${q.toString()}`,
      {
        method: "POST",
      },
    );
  },

  async updates(): Promise<Updates> {
    return apiFetch("/api/update");
  },

  /** The newer version there is, if there is one. */
  async lookForUpdate(): Promise<{ available: string | null }> {
    return apiFetch("/api/update/check", { method: "POST" });
  },

  async installUpdate(): Promise<Updates> {
    return apiFetch("/api/update/install", { method: "POST" });
  },

  /** Refused while a print goes on, unless it is said to be lost. */
  async hostShutdown(losePrint = false): Promise<void> {
    await apiFetch(`/api/host/shutdown${losePrint ? "?lose_print=true" : ""}`, {
      method: "POST",
    });
  },

  async hostReboot(losePrint = false): Promise<void> {
    await apiFetch(`/api/host/reboot${losePrint ? "?lose_print=true" : ""}`, {
      method: "POST",
    });
  },

  async printerCommand(
    command: "start_print" | "pause_print" | "resume_print" | "cancel_print",
    filename?: string,
    adhesionCheck?: boolean,
    /** Once it is warm enough, or whatever the temperature. */
    warmth?: "wait" | "ignore",
    /** In how many seconds it is to be over: it starts accordingly. */
    finishIn?: number,
    /** For how many minutes the resin is stirred first. */
    stir?: number,
  ): Promise<Started | void> {
    let params = filename ? `?filename=${encodeURIComponent(filename)}` : "";
    // Left out, the settings decide.
    if (filename && adhesionCheck !== undefined) {
      params += `&adhesion_check=${adhesionCheck}`;
    }
    if (warmth) params += `&warmth=${warmth}`;
    if (finishIn !== undefined) params += `&finish_in=${finishIn}`;
    if (stir !== undefined) params += `&stir=${stir}`;
    return apiFetch<Started>(`/api/printer/command/${command}${params}`, {
      method: "POST",
    });
  },
};

/**
 * Whether to ask again after a failure. Not when the server said no: it
 * would say so again, and the reader would wait for it three times over.
 */
export function shouldRetry(failures: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
    return false;
  }
  return failures < 3;
}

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

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
