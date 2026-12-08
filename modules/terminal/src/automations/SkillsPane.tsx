import { useEffect, useState } from "react";
import { useRead } from "../data/query";
import { Button } from "../ui/Button";
import { formatInstant } from "../ui/formatTime";
import { UnreachableNotice } from "../ui/UnreachableNotice";
import { Refused, type AutomationsApi, type SkillItem, type SkillRevision, type SkillRevisionLine } from "./automationsApi";

/**
 * Skills as text: the list, one skill's revisions newest first, and the chosen revision's SKILL.md in an editor — saved,
 * it is the next revision by the operator. Files beside SKILL.md are shown and kept as they were.
 */

const NO_SKILLS: SkillItem[] = [];
const NO_REVISIONS: SkillRevisionLine[] = [];

export function SkillsPane({ api }: { api: AutomationsApi }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const [revisionN, setRevisionN] = useState<number | null>(null);
  const [draft, setDraft] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const skills = useRead<SkillItem[]>({
    key: ["automations", "skills"],
    read: (signal) => api.skills(signal),
    initial: NO_SKILLS,
    fallbackMessage: "could not read the skills",
  });
  const revisions = useRead<SkillRevisionLine[]>({
    key: ["automations", "skill-revisions", chosen],
    read: (signal) => (chosen === null ? Promise.resolve(NO_REVISIONS) : api.revisions(chosen, signal)),
    enabled: chosen !== null,
    initial: NO_REVISIONS,
    fallbackMessage: "could not read the revisions",
  });
  const revision = useRead<SkillRevision | null>({
    key: ["automations", "skill-revision", chosen, revisionN],
    read: (signal) => (chosen === null ? Promise.resolve(null) : api.revision(chosen, revisionN, signal)),
    enabled: chosen !== null,
    initial: null,
    fallbackMessage: "could not read the skill",
    onFailure: "forget",
  });
  const shown = revision.value;

  useEffect(() => {
    setDraft(null);
    setProblem(null);
  }, [chosen, revisionN]);

  async function save() {
    if (!shown || draft === null) return;
    setSaving(true);
    setProblem(null);
    try {
      await api.saveSkill(
        shown.name,
        {
          description: shown.description,
          skill_md: draft,
          files: Object.fromEntries(shown.files.map((f) => [f.path, f.content])),
        },
        new AbortController().signal,
      );
      setDraft(null);
      setRevisionN(null);
      revisions.reload();
      revision.reload();
      skills.reload();
    } catch (cause) {
      setProblem(cause instanceof Refused ? [cause.message, ...cause.reasons].join(" — ") : String(cause));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 gap-4">
      <ul className="w-72 shrink-0 space-y-1 overflow-y-auto" aria-label="Skills">
        {skills.status === "error" && <UnreachableNotice onRetry={skills.reload}>{skills.error}</UnreachableNotice>}
        {skills.status === "ready" && skills.value.length === 0 && (
          <li className="text-sm text-ink-muted">No skills yet. `scripts/skill_push.py` uploads one from the repository.</li>
        )}
        {skills.value.map((s) => (
          <li key={s.name}>
            <button
              type="button"
              aria-current={s.name === chosen}
              onClick={() => {
                setChosen(s.name);
                setRevisionN(null);
              }}
              className={[
                "w-full rounded border px-3 py-2 text-left",
                s.name === chosen ? "border-primary-line bg-primary-soft" : "border-border hover:bg-panel-strong",
              ].join(" ")}
            >
              <span className="block text-sm text-ink">{s.name}</span>
              <span className="block text-xs text-ink-faint">
                rev {s.latest_revision} · {s.author} · {s.files} file(s)
                {s.used_by.length > 0 && ` · used by ${s.used_by.join(", ")}`}
              </span>
            </button>
          </li>
        ))}
      </ul>

      {chosen !== null && (
        <div className="flex min-w-0 flex-1 gap-4">
          <div className="flex min-w-0 flex-1 flex-col gap-2">
            {shown && (
              <>
                <p className="text-sm text-ink-muted">{shown.description}</p>
                <textarea
                  aria-label="SKILL.md"
                  className="min-h-0 flex-1 rounded border border-border bg-panel p-2 font-mono text-xs text-ink"
                  value={draft ?? shown.skill_md}
                  onChange={(e) => setDraft(e.target.value)}
                />
                <div className="flex items-center gap-2">
                  <Button tone="primary" disabled={draft === null || draft === shown.skill_md || saving} onClick={save}>
                    {saving ? "Saving…" : "Save as a new revision"}
                  </Button>
                  {problem && <span role="alert" className="text-xs text-critical">{problem}</span>}
                </div>
                {shown.files.length > 0 && (
                  <p className="text-xs text-ink-faint">Files kept with it: {shown.files.map((f) => f.path).join(", ")}</p>
                )}
              </>
            )}
          </div>
          <ul className="w-56 shrink-0 space-y-1 overflow-y-auto" aria-label="Revisions">
            {revisions.value.map((r) => (
              <li key={r.revision}>
                <button
                  type="button"
                  onClick={() => setRevisionN(r.revision)}
                  className={[
                    "w-full rounded border px-2 py-1 text-left text-xs",
                    (revisionN ?? revisions.value[0]?.revision) === r.revision
                      ? "border-primary-line bg-primary-soft"
                      : "border-border hover:bg-panel-strong",
                  ].join(" ")}
                >
                  rev {r.revision} · {r.author === "agent" ? "agent ⚑" : r.author}
                  <span className="block text-ink-faint">{formatInstant(new Date(r.created_at).getTime() / 1000)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
