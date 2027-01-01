import type { CameraProblem } from "@/lib/api";
import type { TextKey } from "@/lib/i18n";

/** Where the pictures are on the home page. */
export const PICTURES = "pictures";

/** What the page says of a camera that gives no picture. */
export const PROBLEMS: Record<CameraProblem, TextKey> = {
  unreachable: "cameras.problem.unreachable",
  no_answer: "cameras.problem.no_answer",
  certificate: "cameras.problem.certificate",
  not_secured: "cameras.problem.not_secured",
  refused: "cameras.problem.refused",
  too_large: "cameras.problem.too_large",
  not_a_picture: "cameras.problem.not_a_picture",
  no_tool: "cameras.problem.no_tool",
  no_camera: "cameras.problem.no_camera",
  failed: "cameras.problem.failed",
};
