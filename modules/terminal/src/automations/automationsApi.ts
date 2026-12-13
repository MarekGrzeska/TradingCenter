/**
 * Automations, their runs, skills and the runner's state, under `/automations` of the workbench — which may not have
 * the package at all: then the state answers 404 and the tab says so. A refused save carries every reason, each starting
 * with the field it is about (`tools: …`), which is how the form puts it beside that field.
 */

import { noIdentity, type Identity } from "../auth/identity";
import type { components } from "../data/contract.automations.generated";
import { jsonClient, statusMapper, type JsonRequest } from "../data/http";
import { MarketDataError } from "../data/types";

type Schemas = components["schemas"];

export type Automation = Schemas["AutomationOut"];
export type AutomationIn = Schemas["AutomationIn"];
export type InputField = Schemas["InputFieldIO"];
export type RunLine = Schemas["RunLineOut"];
export type Run = Schemas["RunOut"];
export type Catalog = Schemas["CatalogOut"];
export type RunnerState = Schemas["StatusOut"];
export type SkillItem = Schemas["SkillItemOut"];
export type SkillRevision = Schemas["SkillRevisionOut"];
export type SkillRevisionLine = Schemas["SkillRevisionLineOut"];
export type InputValue = string | number | boolean;
export type Question = Schemas["QuestionOut"];
export type Hint = Schemas["HintOut"];

/** Whose questions: one automation's, or those one run left. */
export type QuestionsOf = { automation: string } | { runId: number };

/** The questions runs leave and the hints for an automation's next run — what the operator may do from any screen. */
export interface QuestionsApi {
  questions(of: QuestionsOf, signal: AbortSignal): Promise<Question[]>;
  answer(id: number, answer: Schemas["AnswerIn"], signal: AbortSignal): Promise<Question>;
  skip(id: number, signal: AbortSignal): Promise<Question>;
  hints(automation: string, signal: AbortSignal): Promise<Hint[]>;
  saveHint(automation: string, text: string, signal: AbortSignal): Promise<Hint>;
  deleteHint(id: number, signal: AbortSignal): Promise<void>;
}

/** A save or a run the package refused, with each reason it gave. */
export class Refused extends Error {
  readonly reasons: string[];

  constructor(message: string, reasons: string[]) {
    super(message);
    this.name = "Refused";
    this.reasons = reasons;
  }
}

export interface AutomationsApi extends QuestionsApi {
  /** Null when the workbench has no automations package. */
  state(signal: AbortSignal): Promise<RunnerState | null>;
  catalog(signal: AbortSignal): Promise<Catalog>;
  automations(signal: AbortSignal): Promise<Automation[]>;
  save(name: string, automation: AutomationIn, signal: AbortSignal): Promise<void>;
  remove(name: string, signal: AbortSignal): Promise<void>;
  run(name: string, input: Record<string, InputValue>, signal: AbortSignal): Promise<number>;
  runs(signal: AbortSignal): Promise<RunLine[]>;
  readRun(id: number, signal: AbortSignal): Promise<Run>;
  cancel(id: number, signal: AbortSignal): Promise<void>;
  skills(signal: AbortSignal): Promise<SkillItem[]>;
  revisions(name: string, signal: AbortSignal): Promise<SkillRevisionLine[]>;
  revision(name: string, n: number | null, signal: AbortSignal): Promise<SkillRevision>;
  saveSkill(name: string, skill: Schemas["SkillIn"], signal: AbortSignal): Promise<number>;
}

const mapStatus = statusMapper({ 403: "refused", 404: "not-found", 409: "refused", 422: "refused" });

function refusal(cause: unknown): unknown {
  if (!(cause instanceof MarketDataError) || cause.kind !== "refused") return cause;
  const problem = cause.problem as { reasons?: unknown } | undefined;
  const reasons = Array.isArray(problem?.reasons) ? problem.reasons.filter((r): r is string => typeof r === "string") : [];
  return new Refused(cause.message, reasons);
}

export function createAutomationsApi(httpBase: string, identity: Identity = noIdentity): AutomationsApi {
  const http = jsonClient("the automations package", mapStatus, identity);
  const write = async <T>(path: string, method: JsonRequest["method"], body: unknown, signal: AbortSignal): Promise<T> => {
    try {
      return await http.json<T>(`${httpBase}${path}`, { method, body, signal });
    } catch (cause) {
      throw refusal(cause);
    }
  };
  const name = (n: string) => encodeURIComponent(n);
  return {
    async state(signal) {
      try {
        return await http.json<RunnerState>(`${httpBase}/status`, { signal });
      } catch (cause) {
        if (cause instanceof MarketDataError && cause.kind === "not-found") return null;
        throw cause;
      }
    },
    catalog: (signal) => http.json<Catalog>(`${httpBase}/catalog`, { signal }),
    async automations(signal) {
      return (await http.json<Schemas["AutomationsOut"]>(`${httpBase}/automations`, { signal })).automations;
    },
    async save(n, automation, signal) {
      await write(`/automations/${name(n)}`, "PUT", automation, signal);
    },
    async remove(n, signal) {
      await http.send(`${httpBase}/automations/${name(n)}`, { method: "DELETE", signal });
    },
    async run(n, input, signal) {
      return (await write<Schemas["RunStartedOut"]>(`/automations/${name(n)}/runs`, "POST", { input }, signal)).id;
    },
    async runs(signal) {
      return (await http.json<Schemas["RunsOut"]>(`${httpBase}/runs?limit=50`, { signal })).runs;
    },
    readRun: (id, signal) => http.json<Run>(`${httpBase}/runs/${id}`, { signal }),
    async cancel(id, signal) {
      await write(`/runs/${id}/cancel`, "POST", undefined, signal);
    },
    async skills(signal) {
      return (await http.json<Schemas["SkillsOut"]>(`${httpBase}/skills`, { signal })).skills;
    },
    async revisions(n, signal) {
      return (await http.json<Schemas["SkillRevisionsOut"]>(`${httpBase}/skills/${name(n)}/revisions`, { signal }))
        .revisions;
    },
    revision: (n, revision, signal) =>
      http.json<SkillRevision>(
        revision === null ? `${httpBase}/skills/${name(n)}` : `${httpBase}/skills/${name(n)}/revisions/${revision}`,
        { signal },
      ),
    async saveSkill(n, skill, signal) {
      return (await write<Schemas["SkillSavedOut"]>(`/skills/${name(n)}`, "PUT", skill, signal)).revision;
    },
    async questions(of, signal) {
      const query = "automation" in of ? `automation=${name(of.automation)}` : `run_id=${of.runId}`;
      return (await http.json<Schemas["QuestionsOut"]>(`${httpBase}/questions?${query}`, { signal })).questions;
    },
    answer: (id, answer, signal) => write<Question>(`/questions/${id}/answer`, "POST", answer, signal),
    skip: (id, signal) => write<Question>(`/questions/${id}/skip`, "POST", undefined, signal),
    async hints(automation, signal) {
      return (await http.json<Schemas["HintsOut"]>(`${httpBase}/hints?automation=${name(automation)}`, { signal })).hints;
    },
    saveHint: (automation, text, signal) => write<Hint>(`/automations/${name(automation)}/hints`, "POST", { text }, signal),
    async deleteHint(id, signal) {
      try {
        await http.send(`${httpBase}/hints/${id}`, { method: "DELETE", signal });
      } catch (cause) {
        throw refusal(cause);
      }
    },
  };
}

/** The reasons about one field — `tools: …` is the tools' — and those about no field the form shows. */
export function reasonsFor(reasons: string[], field: string): string[] {
  return reasons.filter((r) => r.startsWith(`${field}:`) || r.startsWith(`${field}.`)).map((r) => r.replace(/^[^:]+:\s*/, ""));
}

const DAYS = ["", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** "06:30 Mon–Fri", "08:00, 21:00 every day", or "by hand". */
export function describeSchedule(schedule: Automation["schedule"]): string {
  if (!schedule) return "by hand";
  const days = [...(schedule.days ?? [])].sort();
  const when =
    days.length === 7 ? "every day" : days.join(",") === "1,2,3,4,5" ? "Mon–Fri" : days.map((d) => DAYS[d]).join(" ");
  return `${schedule.times.join(", ")} ${when}`;
}

/** How long a run took, or has taken so far. */
export function runDuration(run: RunLine, now: Date): string | null {
  if (!run.started_at) return null;
  const end = run.finished_at ? new Date(run.finished_at) : now;
  const seconds = Math.max(0, Math.round((end.getTime() - new Date(run.started_at).getTime()) / 1000));
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}
