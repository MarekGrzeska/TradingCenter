// One JSON client per back end: a token for its audience on every request, one retry with a fresh token when the server
// says 401, and a failure told in the app's own terms — the source is out of reach, the session is over, or the server
// refused (status 403 is the door saying this caller or role may not).
import { SignInRequired } from "../auth/session.ts";
import type { Audience } from "../config.ts";

/** One thing a refusal says is wrong, and the field it is wrong in (a dotted path into what was sent). */
export interface FieldDefect {
  field: string;
  message: string;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly defects: FieldDefect[] = [],
  ) {
    super(message);
  }
}

export interface Http {
  json<T>(path: string, init?: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal }): Promise<T>;
  /** The raw response, for a stream. Same token, same retry. */
  raw(path: string, init?: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal }): Promise<Response>;
  base: string;
}

export interface HttpOptions {
  base: string;
  audience: Audience;
  getToken(audience: Audience, options?: { force?: boolean }): Promise<string>;
  onForbidden?(): void;
  fetcher?: typeof fetch;
}

/** The detail the back end gave, when it gave one in either of its shapes, and the fields a refusal named. */
async function refusalOf(response: Response): Promise<{ message: string; defects: FieldDefect[] }> {
  const fallback = `${response.status} ${response.statusText}`.trim();
  try {
    const body = (await response.json()) as { detail?: unknown; reasons?: unknown };
    const detail = body.detail;
    // The automations package says what was refused in `detail` and why in `reasons`.
    const reasons = Array.isArray(body.reasons) ? body.reasons.filter((r): r is string => typeof r === "string") : [];
    if (typeof detail === "string") return { message: reasons.length ? `${detail}: ${reasons.join("; ")}` : detail, defects: [] };
    if (detail !== null && typeof detail === "object" && "detail" in detail && typeof (detail as { detail: unknown }).detail === "string") {
      const problem = detail as { detail: string; defects?: unknown };
      const defects = Array.isArray(problem.defects) ? problem.defects.filter((d): d is FieldDefect => typeof d?.field === "string" && typeof d?.message === "string") : [];
      return { message: problem.detail, defects };
    }
  } catch {
    // Not JSON: the status line says enough.
  }
  return { message: fallback, defects: [] };
}

export function createHttp(options: HttpOptions): Http {
  const fetcher = options.fetcher ?? fetch;

  const send = async (path: string, init: Parameters<Http["raw"]>[1] = {}): Promise<Response> => {
    const attempt = async (force: boolean) => {
      const token = await options.getToken(options.audience, { force });
      // An upload goes as it is: React Native writes the multipart boundary into content-type itself.
      const form = init.body instanceof FormData;
      return fetcher(`${options.base}${path}`, {
        method: init.method ?? "GET",
        headers: {
          authorization: `Bearer ${token}`,
          ...(init.body === undefined || form ? {} : { "content-type": "application/json" }),
          ...init.headers,
        },
        body: init.body === undefined ? undefined : form ? (init.body as FormData) : JSON.stringify(init.body),
        signal: init.signal,
      });
    };
    let response = await attempt(false);
    if (response.status === 401) response = await attempt(true);
    if (response.status === 401) throw new SignInRequired();
    if (response.status === 403) options.onForbidden?.();
    if (!response.ok) {
      const refusal = await refusalOf(response);
      throw new ApiError(response.status, refusal.message, refusal.defects);
    }
    return response;
  };

  return {
    base: options.base,
    raw: send,
    async json<T>(path: string, init?: Parameters<Http["raw"]>[1]) {
      const response = await send(path, init);
      return (response.status === 204 ? undefined : await response.json()) as T;
    },
  };
}

export type Failure = "session" | "unreachable" | "refused" | "unknown";

/** What went wrong, in the three kinds the screens tell apart (spec ios-app: a source out of reach is not an expired session). */
export function classify(error: unknown): Failure {
  if (error instanceof SignInRequired) return "session";
  if (error instanceof ApiError) return error.status >= 500 ? "unreachable" : "refused";
  if (error instanceof TypeError || (error instanceof Error && /network request failed|network error|offline|timed out/i.test(error.message))) {
    return "unreachable";
  }
  return "unknown";
}
