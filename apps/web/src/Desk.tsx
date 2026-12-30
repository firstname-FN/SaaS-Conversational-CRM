import { useEffect, useState } from "react";
import {
  AlarmClock,
  ArrowUpRight,
  CalendarClock,
  Check,
  ChevronDown,
  CircleCheck,
  Clock3,
  Inbox,
  RefreshCw,
  SlidersHorizontal,
  Users,
} from "lucide-react";
import { post, type Access } from "./Access";
import { EnquiryHistory } from "./Product";
import "./desk.css";

const buckets = {
  open: "Open work",
  overdue: "Overdue",
  today: "Due today",
  upcoming: "Upcoming",
  unscheduled: "No next step",
  done: "Completed",
  all: "All work",
};
type Bucket = keyof typeof buckets;
type Filters = { bucket: Bucket; lane: number | null; high: boolean };
type View = Filters & { name: string };
type Member = { id: string; epoch: string; role: string; rights: string[] };
export type DeskConfig = {
  version: number;
  today: string;
  lanes: string[];
  fields: Record<string, string>;
  pin: string;
  rights: string[];
  members: Member[] | null;
  views: View[];
};
type Row = {
  id: string;
  reference: string;
  label: string;
  interest: string;
  stage: string;
  assigned: string;
  mine: boolean;
  valid: boolean;
  revision: number;
  version: number;
  task: string | null;
  due: string | null;
  lane: number;
  bucket: Bucket;
  urgent: boolean;
  done: string | null;
  history:
    | { due: string | null; action: string; version: number; task: string | null; recorded: string }[]
    | null;
};
type Result = {
  counts: Partial<Record<Bucket, number>> | null;
  total: number;
  rows: Row[];
  team:
    | { mine: boolean; assigned: string; pending: number; late: number; completed: number; won: number }[]
    | null;
};
type Props = {
  workspace: Access;
  name: string;
  refresh: (afterWrite?: boolean) => Promise<void>;
  open: (reference: string) => void;
  go: (page: "enquiries" | "team" | "controls" | "appearance") => void;
};
type Save = (body: object, message: string, path?: string) => Promise<boolean>;
const base: Filters = { bucket: "open", lane: null, high: false };
const titles = {
  schedule: "Schedule follow-ups",
  complete: "Complete tasks",
  move: "Move work stages",
  assign: "Assign enquiries to agents",
};
const short = (s: string) => s.slice(0, 8);
const metrics = [
  ["overdue", AlarmClock],
  ["today", Clock3],
  ["upcoming", CalendarClock],
  ["done", CircleCheck],
] as const;

export function Desk({ workspace: w, name, refresh, open, go }: Props) {
  const d = w.desk!;
  const owner = w.capability === "workspace_owner";
  const sales = w.capability === "sales_agent";
  const [tab, setTab] = useState("Work queue");
  const [query, setQuery] = useState({ ...base, offset: 0, person: null as string | null });
  const [data, setData] = useState<Result | null>(null);
  const [editing, setEditing] = useState(""),
    [view, setView] = useState("");
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState(""),
    [failed, setFailed] = useState(false);
  const readOnly = !w.fresh || w.service_phase === "grace";
  // A write receipt is not a refreshed queue. Keep edits locked until both reads settle.
  const [receipt, setReceipt] = useState("");
  const disabled = readOnly || busy || !data;
  let status = message || receipt;
  if (busy) status = receipt ? "Change received. Refreshing workspace…" : "Saving…";
  else if (receipt && !data) {
    status = failed
      ? "Change received, but the queue did not refresh. Retry the refresh, not the save."
      : "Refreshing follow-ups…";
  }
  function refreshWork() {
    setFailed(false);
    setData(null);
    setMessage("");
    if (data) setReceipt("");
    void refresh();
  }
  useEffect(() => {
    if (busy) return;
    let current = true;
    setFailed(false);
    setData(null);
    setEditing("");
    post("desk/queue", query, w.view_id)
      .then((res) => res.json())
      .then((result) => {
        if (current) setData(result);
      })
      .catch(() => {
        if (current) setFailed(true);
      });
    return () => {
      current = false;
    };
  }, [query, w.view_id, w.as_of, busy]);
  const change = (patch: Partial<typeof query>) => {
    if (busy) return;
    if (data) setReceipt("");
    setQuery({ ...query, offset: 0, ...patch });
    setData(null);
    setEditing("");
    setMessage("");
  };
  const save: Save = async (body, success, path = "desk/change") => {
    if (disabled) return false;
    setBusy(true);
    setData(null);
    setReceipt("");
    setMessage("");
    let committed = false;
    try {
      await post(path, path === "desk/change" ? { ...body, config: d.version } : body, w.view_id);
      committed = true;
      setReceipt(success);
      setEditing("");
      setQuery((q) => ({ ...q, offset: 0 }));
      return true;
    } catch (e) {
      setMessage(
        e instanceof Error && e.message === "422"
          ? "Check dates, names and unique fields."
          : "Change not confirmed. Review the latest permissions and records before trying again.",
      );
      return false;
    } finally {
      await refresh(committed);
      setBusy(false);
    }
  };
  const controls = w.controls;
  const count = (k: Bucket) => (data ? (data.counts?.[k] ?? 0) : "—");
  return (
    <section className="desk" aria-label="Work dashboard">
      <div className="desk-heading">
        <div>
          <small>
            {sales
              ? "Sales agent"
              : w.capability === "supervisor"
                ? "Supervisor"
                : owner
                  ? "Business owner"
                  : "Administrator"}{" "}
            · {d.today} · {w.zone}
          </small>
          <h2>{sales ? "My work" : w.capability === "supervisor" ? "Team workload" : name}</h2>
        </div>
        <div className="desk-actions">
          <button
            className="secondary"
            aria-label="Refresh work"
            disabled={busy}
            onClick={refreshWork}
          >
            <RefreshCw />
          </button>
          <button className="primary" disabled={!w.pipeline} onClick={() => go("enquiries")}>
            Open pipeline <ArrowUpRight />
          </button>
        </div>
      </div>
      <div className="desk-tabs">
        {["Work queue", ...(owner ? ["Customize", "Permissions"] : [])].map((t) => (
          <button
            key={t}
            disabled={busy}
            aria-pressed={tab === t}
            onClick={() => {
              if (data) setReceipt("");
              setTab(t);
              setMessage("");
            }}
          >
            {t === "Customize" ? <SlidersHorizontal /> : t === "Permissions" ? <Users /> : <Inbox />}
            {t}
          </button>
        ))}
      </div>
      {readOnly && (
        <p className="desk-note">
          {w.service_phase === "grace"
            ? "Work queue is read only during grace."
            : "Verify again to make changes."}
        </p>
      )}
      {status && (
        <p className="desk-note" role="status">
          {status}
        </p>
      )}
      {failed && (
        <div className="desk-actions">
          <p role="alert">Queue unavailable.</p>
          <button className="secondary" onClick={refreshWork}>Retry refresh</button>
        </div>
      )}
      {tab === "Customize" && owner && (
        <Customize
          key={d.version}
          d={d}
          save={save}
          disabled={disabled}
          appearance={() => go("appearance")}
        />
      )}
      {tab === "Permissions" && owner && (
        <Permissions key={d.version} d={d} save={save} disabled={disabled} team={() => go("team")} />
      )}
      {tab === "Work queue" && (
        <>
          <div className="desk-metrics">
            {metrics.map(([key, Icon]) => (
              <button
                className={"card " + key}
                key={key}
                aria-pressed={query.bucket === key}
                onClick={() => change({ bucket: query.bucket === key ? "open" : key })}
              >
                <span>
                  <Icon />
                </span>
                <strong>{count(key)}</strong>
                <small>{buckets[key]}</small>
              </button>
            ))}
          </div>
          <div className="desk-grid">
            <section className="card desk-list">
              <div className="line">
                <h3>{sales ? "My follow-ups" : "Follow-ups"}</h3>
                <small>{data ? `${data.total} result${data.total === 1 ? "" : "s"}` : failed ? "Unavailable" : "Refreshing…"}</small>
              </div>
              <div className="desk-actions">
                <select
                  aria-label="Task status"
                  value={query.bucket}
                  onChange={(e) => change({ bucket: e.target.value as Bucket })}
                >
                  {Object.entries(buckets).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Work stage"
                  value={query.lane ?? ""}
                  onChange={(e) => change({ lane: e.target.value === "" ? null : Number(e.target.value) })}
                >
                  <option value="">All stages</option>
                  {d.lanes.map((s, i) => (
                    <option value={i} key={i}>
                      {s}
                    </option>
                  ))}
                </select>
                <button
                  className="secondary"
                  aria-pressed={query.high}
                  onClick={() => change({ high: !query.high })}
                >
                  High priority
                </button>
                {query.person && (
                  <button className="secondary" onClick={() => change({ person: null })}>
                    {short(query.person)} ×
                  </button>
                )}
                <button className="link" onClick={() => change({ ...base, person: null })}>
                  Reset
                </button>
              </div>
              <details className="desk-saved">
                <summary>Saved views · {busy ? "Updating…" : d.views.length}</summary>
                {d.views.map(({ name, ...f }) => (
                  <div key={name} className="line">
                    <button className="link" onClick={() => change({ ...f, person: null })}>
                      {name}
                    </button>
                    <button
                      disabled={disabled}
                      onClick={() =>
                        void save(
                          { op: "views", previous: d.views, views: d.views.filter((v) => v.name !== name) },
                          "View removed.",
                        )
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <form
                  className="desk-actions"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const { bucket, lane, high } = query;
                    void save(
                      {
                        op: "views",
                        previous: d.views,
                        views: [...d.views, { name: view, bucket, lane, high }],
                      },
                      "Personal view saved.",
                    ).then((ok) => {
                      if (ok) setView("");
                    });
                  }}
                >
                  <input
                    disabled={disabled}
                    aria-label="View name"
                    maxLength={28}
                    required
                    placeholder="Name this filter"
                    value={view}
                    onChange={(e) => setView(e.target.value)}
                  />
                  <button disabled={disabled || d.views.length >= 6 || !!query.person} className="secondary">
                    Save view
                  </button>
                </form>
                <small>
                  Private to you · up to six status, stage and priority filters. Clear member filters to save.
                </small>
              </details>
              {failed ? null : !data ? (
                !busy && !receipt && <p role="status">Loading follow-ups…</p>
              ) : !data.rows.length ? (
                <div className="desk-empty">
                  <Inbox />
                  <h3>No matching work</h3>
                  <p>Check another filter or open the pipeline to review enquiries.</p>
                </div>
              ) : (
                data.rows.map((row) => (
                  <div className="desk-row" key={row.id}>
                    <button
                      className="desk-toggle"
                      aria-expanded={editing === row.id}
                      onClick={() => setEditing(editing === row.id ? "" : row.id)}
                    >
                      <span className="desk-avatar">{row.label.slice(0, 1).toUpperCase()}</span>
                      <span>
                        <strong>{row.label}</strong>
                        <small>
                          {row.reference} · {d.lanes[row.lane]} ·{" "}
                          {!row.valid ? "Needs assignment" : row.mine ? "You" : short(row.assigned)}
                        </small>
                      </span>
                      <span className={"desk-due " + row.bucket}>
                        <b>
                          {row.urgent ? "High · " : ""}
                          {row.task ?? "Schedule"}
                        </b>
                        <small>
                          {buckets[row.bucket]}
                          {row.due ? " · " + row.due : ""}
                        </small>
                      </span>
                      <ChevronDown />
                    </button>
                    {editing === row.id && (
                      <Editor row={row} refresh={refresh} w={w} save={save} disabled={disabled} open={open} />
                    )}
                  </div>
                ))
              )}
              <div className="line">
                <button
                  className="link"
                  disabled={query.offset === 0}
                  onClick={() => change({ offset: query.offset - 8 })}
                >
                  Previous
                </button>
                <small>Page {1 + query.offset / 8}</small>
                <button
                  className="link"
                  disabled={!data || query.offset + 8 >= data.total}
                  onClick={() => change({ offset: query.offset + 8 })}
                >
                  Next
                </button>
              </div>
            </section>
            <div className="desk-side">
              {controls && (
                <section className="card">
                  <div className="line">
                    <h3>Subscription</h3>
                    <b className="count">{w.service_phase}</b>
                  </div>
                  <h2>{controls.plan} plan</h2>
                  {(
                    [
                      ["Seats", controls.occupied!, controls.seats!],
                      ["Contacts", controls.used, controls.limit],
                    ] as const
                  ).map(([title, n, max]) => (
                    <div key={title}>
                      <div className="line">
                        <b>{title}</b>
                        <small>
                          {n} / {max}
                        </small>
                      </div>
                      <progress aria-label={title} value={Math.min(n, max)} max={max} />
                      <small>{n > max ? `${n - max} above limit` : `${max - n} remaining`}</small>
                    </div>
                  ))}
                  <button className="link" onClick={() => go("controls")}>
                    Workspace controls <ArrowUpRight />
                  </button>
                </section>
              )}
              {data?.team && (
                <section className="card">
                  <h3>Team workload</h3>
                  <small>All visible work · select a member</small>
                  {data.team.map((m) => (
                    <button
                      key={m.assigned}
                      className="desk-team"
                      aria-pressed={query.person === m.assigned}
                      onClick={() => change({ ...base, person: m.assigned })}
                    >
                      <b>{m.mine ? "You" : short(m.assigned)}</b>
                      <span>
                        {m.pending} open · {m.late} late
                      </span>
                      <small>
                        {m.completed} completed · {m.won} won
                      </small>
                    </button>
                  ))}
                </section>
              )}
              <section className="card">
                <h3>Next actions</h3>
                <p>
                  Follow-ups use the workspace date. Completing one records the outcome here, without sending
                  a message or placing a call.
                </p>
                <button className="link" onClick={() => change({ bucket: "unscheduled" })}>
                  No next step · {count("unscheduled")} <ArrowUpRight />
                </button>
              </section>
            </div>
          </div>
        </>
      )}
    </section>
  );
}

function Editor({
  row: r,
  refresh,
  w,
  save,
  disabled,
  open,
}: {
  row: Row;
  refresh: Props["refresh"];
  w: Access;
  save: Save;
  disabled: boolean;
  open: Props["open"];
}) {
  const d = w.desk!;
  const [task, setTask] = useState(r.task ?? "Call"),
    [due, setDue] = useState(r.done ? d.today : (r.due ?? d.today)),
    [urgent, setUrgent] = useState(r.urgent);
  const [lane, setLane] = useState(r.lane),
    [agent, setAgent] = useState(""),
    [review, setReview] = useState(false);
  const key = { id: r.id, revision: r.revision, version: r.version };
  const [showHistory, setShowHistory] = useState(false);
  const closed = r.stage === "closed";
  return (
    <div className="desk-editor">
      <p>
        {r.interest} · {r.stage}
      </p>
      <div className="contact-actions">
        <button className="link" aria-expanded={showHistory} onClick={() => setShowHistory(!showHistory)}>
          {showHistory ? "Hide stage history" : "Show stage history"}
        </button>
        {["workspace_owner", "admin"].includes(w.capability) && (
          <button className="link" onClick={() => open(r.reference)}>
            View enquiry history <ArrowUpRight />
          </button>
        )}
      </div>
      {showHistory && <EnquiryHistory workspace={w} refresh={refresh} id={r.id} />}
      {!closed && d.rights.includes("schedule") && (
        <form
          className="desk-actions"
          onSubmit={(e) => {
            e.preventDefault();
            void save({ ...key, op: "schedule", task, due, urgent }, "Follow-up scheduled.");
          }}
        >
          <label>
            Next action
            <select disabled={disabled} value={task} onChange={(e) => setTask(e.target.value)}>
              {["Call", "Email", "Review", "Prepare quote", "Check documents"].map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
          <label>
            Due date
            <input disabled={disabled} required type="date" value={due} onChange={(e) => setDue(e.target.value)} />
          </label>
          <label>
            <input disabled={disabled} type="checkbox" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} /> High
            priority
          </label>
          <button className="secondary" disabled={disabled}>
            Save follow-up
          </button>
        </form>
      )}
      {r.task && !r.done && d.rights.includes("complete") && (
        <button
          className="primary"
          disabled={disabled}
          onClick={() => void save({ ...key, op: "complete" }, "Follow-up completed.")}
        >
          <Check /> Mark complete
        </button>
      )}
      {!closed && d.rights.includes("move") && (
        <div className="desk-actions">
          <label>
            Work stage
            <select disabled={disabled} value={lane} onChange={(e) => setLane(Number(e.target.value))}>
              {d.lanes.map((t, i) => (
                <option value={i} key={i}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <button
            disabled={disabled || lane === r.lane}
            className="secondary"
            onClick={() => void save({ ...key, op: "move", lane }, "Work stage changed.")}
          >
            Move stage
          </button>
        </div>
      )}
      {!closed && d.rights.includes("assign") && !!w.agents?.length && (
        <div className="desk-actions">
          <label>
            Sales agent
            <select value={agent} disabled={disabled || review} onChange={(e) => setAgent(e.target.value)}>
              <option value="">Choose agent</option>
              {w.agents.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </label>
          <button
            disabled={disabled || !agent || agent === r.assigned}
            className="secondary"
            onClick={() =>
              review
                ? void save(
                    { id: r.id, revision: r.revision, action: "assign", agent },
                    "Assignment updated.",
                    "deals/change",
                  )
                : setReview(true)
            }
          >
            {review ? "Confirm assignment" : "Review assignment"}
          </button>
          {review && <button onClick={() => setReview(false)}>Cancel</button>}
        </div>
      )}
      {r.history && (
        <>
          <h4>Recent changes</h4>
          {r.history.map((h) => (
            <p key={h.version}>
              {h.action} · {h.task} {h.due} ·{" "}
              {new Date(h.recorded).toLocaleString(undefined, { timeZone: w.zone })}
            </p>
          ))}
        </>
      )}
    </div>
  );
}

type SettingsProps = { d: DeskConfig; save: Save; disabled: boolean };
function Customize({ d, save, disabled, appearance }: SettingsProps & { appearance: () => void }) {
  const [lanes, setLanes] = useState(d.lanes),
    [fields, setFields] = useState(Object.entries(d.fields)),
    [pin, setPin] = useState(d.pin);
  return (
    <form
      className="card desk-config"
      onSubmit={(e) => {
        e.preventDefault();
        void save(
          { op: "configure", lanes, fields: Object.fromEntries(fields), pin },
          "Workspace preferences saved.",
        );
      }}
    >
      <div>
        <h3>Work stages</h3>
        <p>
          Rename stages in place or append up to six. These organize work without changing the sales
          lifecycle.
        </p>
        {lanes.map((v, i) => (
          <label key={i}>
            Stage {i + 1}
            <input
              required
              maxLength={28}
              disabled={disabled}
              value={v}
              onChange={(e) => setLanes(lanes.map((a, j) => (j === i ? e.target.value : a)))}
            />
          </label>
        ))}
        <button
          type="button"
          className="link"
          disabled={disabled || lanes.length === 6}
          onClick={() => setLanes([...lanes, ""])}
        >
          + Add stage
        </button>
      </div>
      <div>
        <h3>Contact field templates</h3>
        <p>
          Optional shortcuts in Contacts. Types are checked on the next edit. Removing a template keeps
          existing data.
        </p>
        {fields.map(([key, kind], i) => (
          <div className="desk-actions" key={i}>
            <input
              disabled={disabled}
              aria-label={`Template name ${i + 1}`}
              placeholder="Field_name"
              pattern="[A-Za-z][A-Za-z0-9_]{0,23}"
              required
              value={key}
              onChange={(e) => setFields(fields.map((a, j) => (j === i ? [e.target.value, kind] : a)))}
            />
            <select
              disabled={disabled}
              aria-label={`Template type ${i + 1}`}
              value={kind}
              onChange={(e) => setFields(fields.map((a, j) => (j === i ? [key, e.target.value] : a)))}
            >
              <option>text</option>
              <option>number</option>
              <option>date</option>
            </select>
            <button type="button" disabled={disabled} onClick={() => setFields(fields.filter((_, j) => j !== i))}>
              Remove
            </button>
          </div>
        ))}
        <button
          type="button"
          disabled={disabled || fields.length >= 5}
          className="link"
          onClick={() => setFields([...fields, ["", "text"]])}
        >
          + Add template
        </button>
        <label>
          Pin after Overview
          <select disabled={disabled} value={pin} onChange={(e) => setPin(e.target.value)}>
            {["contacts", "enquiries", "team", "controls"].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <button type="button" className="link" onClick={appearance}>
          Brand appearance <ArrowUpRight />
        </button>
      </div>
      <button
        className="primary"
        disabled={disabled || new Set(fields.map(([k]) => k.toLowerCase())).size !== fields.length}
      >
        Save preferences
      </button>
    </form>
  );
}
function Permissions({ d, save, disabled, team }: SettingsProps & { team: () => void }) {
  const [member, setMember] = useState<Member | null>(null),
    [rights, setRights] = useState<string[]>([]),
    [review, setReview] = useState(false);
  return (
    <section className="card">
      <h3>Effective work permissions</h3>
      <p>
        Limit active administrators, supervisors and agents. These switches cannot expand team scope or grant
        owner rights. Other roles have no work-edit permissions.
      </p>
      <button className="link" onClick={team}>
        Manage team <ArrowUpRight />
      </button>
      <label>
        Team member
        <select
          disabled={review}
          value={member?.id ?? ""}
          onChange={(e) => {
            const m = d.members?.find((m) => m.id === e.target.value) ?? null;
            setMember(m);
            setRights(m?.rights ?? []);
          }}
        >
          <option value="">Select a member</option>
          {d.members?.map((m) => (
            <option key={m.id} value={m.id}>
              {m.role} · {m.id}
            </option>
          ))}
        </select>
      </label>
      {member && (
        <>
          {Object.entries(titles).map(([k, t]) => (
            <label key={k}>
              <input
                type="checkbox"
                disabled={disabled || review || (member.role === "sales_agent" && k === "assign")}
                checked={rights.includes(k)}
                onChange={() =>
                  setRights(rights.includes(k) ? rights.filter((r) => r !== k) : [...rights, k])
                }
              />{" "}
              {t}
            </label>
          ))}
          {review && (
            <p>
              Scope:{" "}
              {member.role === "supervisor"
                ? "linked agents only"
                : member.role === "sales_agent"
                  ? "assigned enquiries only"
                  : "workspace enquiries"}
              . Allowed after sign-in:{" "}
              {Object.entries(titles)
                .filter(([k]) => rights.includes(k))
                .map(([, v]) => v)
                .join(", ") || "No work edits"}
              . This signs the member out of this workspace.
            </p>
          )}
          <button
            disabled={disabled}
            className="primary"
            onClick={() =>
              review
                ? void save(
                    {
                      op: "access",
                      member: member.id,
                      epoch: member.epoch,
                      disabled: Object.keys(titles).filter((k) => !rights.includes(k)),
                    },
                    "Permissions updated.",
                  )
                : setReview(true)
            }
          >
            {review ? "Confirm permissions" : "Review permissions"}
          </button>
          {review && <button onClick={() => setReview(false)}>Cancel</button>}
        </>
      )}
    </section>
  );
}
