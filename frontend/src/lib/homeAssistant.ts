import type { HomeAssistantProblem } from "@/lib/api";
import type { TextKey } from "@/lib/i18n";

const PROBLEMS: Record<HomeAssistantProblem, TextKey> = {
  unreachable: "homeAssistant.problem.unreachable",
  no_answer: "homeAssistant.problem.no_answer",
  certificate: "homeAssistant.problem.certificate",
  not_secured: "homeAssistant.problem.not_secured",
  token_refused: "homeAssistant.problem.token_refused",
  unknown_target: "homeAssistant.problem.unknown_target",
  no_temperature: "homeAssistant.problem.no_temperature",
  no_timer: "homeAssistant.problem.no_timer",
  not_followed: "homeAssistant.problem.not_followed",
  failed: "homeAssistant.problem.failed",
};

/** What the page says when Home Assistant did not do what it was asked. */
export const problemText = (problem: HomeAssistantProblem): TextKey =>
  PROBLEMS[problem] ?? PROBLEMS.failed;
