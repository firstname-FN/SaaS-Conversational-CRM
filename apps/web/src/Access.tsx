import { useId, useEffect, useEffectEvent, useRef, useState } from "react";
import { ChartLine, BarChart3, KeyRound, Monitor, Users, UserPlus, X } from "lucide-react";

type Access = {
  desk?: import("./Desk").DeskConfig;
  service_phase?: "trial" | "current" | "grace";
  view_id: string;
  zone: string;
  capability: string;
  fresh: boolean;
  as_of: string;
  intake?: {
    day: string;
    priority: string;
    total: number;
    waiting: number;
    qualified: number;
    won: number;
  }[];
  agents?: string[];
  analytics?: {
    contacts: number;
    urgent: number;
    open: number;
    proposal: number;
    won: number;
    lost: number;
    forecast: string;
    won_value: string;
  };
  controls?: {
    seats?: number;
    occupied?: number;
    plan: string;
    limit: number;
    used: number;
    links: { viewer: string; agent: string; active: boolean }[] | null;
    requests: { id: string; expires: string; records: Record<string, number> }[] | null;
    wallet: {
      currency: string;
      cap: string;
      settled: string;
      held: string;
      available: string;
      entries: { kind: string; amount: string; happened_at: string }[] | null;
    } | null;
  };
  pipeline?: Partial<Record<"new" | "qualified" | "closed", number>>;
  devices: { ref: string; kind: "session" | "passkey"; created: string }[];
  summary: { day: string; signins: number; changes: number }[];
};
type Props = { workspace: Access; refresh: () => Promise<void> };
const roleNames: Record<string, string> = {
  workspace_owner: "Workspace owner",
  admin: "Administrator",
  readonly: "Read only",
  supervisor: "Supervisor",
  content_manager: "Content manager",
  sales_agent: "Sales agent",
};
const assignable = ["admin", "readonly", "sales_agent", "content_manager", "supervisor"];

export async function post(path: string, body: object, view?: string) {
  return sendJson("POST", path, body, view);
}
export async function sendJson(method: "POST" | "DELETE", path: string, body: object, view?: string) {
  const r = await fetch("/api/" + path, {
    method,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-Omni-Request": "1",
      ...(view ? { "X-Omni-Context": view } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(String(r.status));
  return r;
}
function useAction(refresh: Props["refresh"]) {
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  async function act(run: () => Promise<void>, success: string) {
    if (busy) return;
    setBusy(true);
    setMessage("");
    try {
      await run();
      setMessage(success);
      await refresh();
    } catch (e) {
      const code = e instanceof Error ? e.message : "";
      if (code === "401" || code === "409" || code === "403") await refresh();
      setMessage(
        e instanceof DOMException
          ? "Passkey prompt cancelled or unavailable."
          : code === "429"
            ? "Please wait a minute before trying again."
            : code === "403"
              ? "Access denied. Check permissions and verify again."
              : code === "409"
                ? "The workspace changed. Review the current state."
                : "Unable to confirm this action. Check access before retrying.",
      );
    } finally {
      setBusy(false);
    }
  }
  return { act, busy, message };
}

export function Passkeys({
  workspace,
  refresh,
  enabled,
}: {
  workspace: Access | null;
  refresh: Props["refresh"];
  enabled: boolean;
}) {
  const { act, busy, message } = useAction(refresh);
  const [remove, setRemove] = useState("");
  const supported =
    window.isSecureContext &&
    typeof PublicKeyCredential !== "undefined" &&
    typeof PublicKeyCredential.parseCreationOptionsFromJSON === "function" &&
    typeof PublicKeyCredential.parseRequestOptionsFromJSON === "function" &&
    typeof PublicKeyCredential.prototype.toJSON === "function";
  async function ceremony() {
    const action = workspace ? "register" : "login";
    const path = `passkeys/${action}/`;
    const options = await (await post(path + "begin", {}, workspace?.view_id)).json();
    const credential = workspace
      ? await navigator.credentials.create({
          publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(options),
        })
      : await navigator.credentials.get({
          publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options),
        });
    if (!(credential instanceof PublicKeyCredential)) throw new Error();
    await post(path + "finish", credential.toJSON(), workspace?.view_id);
  }
  return (
    <section className="access">
      <h3>
        <KeyRound />
        Passkeys
      </h3>
      <p>
        {workspace
          ? "Use device verification for future sign-ins."
          : enabled
            ? "Use a passkey registered on this workspace origin."
            : "Passkeys require a connected identity service and a verified workspace."}
      </p>
      {!supported ? (
        <small>
          This browser cannot use passkeys here. Open the trusted address with a compatible browser.
        </small>
      ) : (
        enabled && (
          <button
            className="primary"
            disabled={busy || workspace?.service_phase === "grace" || (!!workspace && !workspace.fresh)}
            onClick={() => void act(ceremony, workspace ? "Passkey added." : "Signed in.")}
          >
            {workspace ? "Add a passkey" : "Sign in with a passkey"}
          </button>
        )
      )}
      {workspace && !workspace.fresh && <p>Sign out and verify again to manage access.</p>}
      {workspace && (
        <>
          <h3>
            <Monitor />
            Your access
          </h3>
          {workspace.devices.map((d) => (
            <div key={d.ref} className="entry">
              <div>
                <strong>
                  {d.kind === "passkey"
                    ? "Passkey"
                    : d.ref === workspace.view_id
                      ? "This session"
                      : "Other session"}
                </strong>
                <small>
                  {new Date(d.created).toLocaleString(undefined, {
                    timeZone: workspace.zone,
                    timeZoneName: "short",
                  })}
                </small>
              </div>
              {d.ref !== workspace.view_id &&
                (remove === d.ref ? (
                  <div>
                    <p>
                      {d.kind === "passkey" ? "Remove this key and end other sessions?" : "End this session?"}
                    </p>
                    <button
                      disabled={busy}
                      onClick={() =>
                        void act(async () => {
                          await post("devices/revoke", { ref: d.ref, kind: d.kind }, workspace.view_id);
                          setRemove("");
                        }, "Access revoked.")
                      }
                    >
                      Confirm
                    </button>{" "}
                    <button onClick={() => setRemove("")}>Cancel</button>
                  </div>
                ) : (
                  <button disabled={busy || !workspace.fresh} onClick={() => setRemove(d.ref)}>
                    Revoke
                  </button>
                ))}
            </div>
          ))}
        </>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  );
}

type Review =
  | { action: "role"; person: string; previous: string; role: string }
  | { action: "invite" | "cancel" | "remove"; person: string; role: string };
type DirectoryPage = {
  entries: { person: string; role_name: string; expires_at: string | null }[];
  next: string | null;
};

function Directory({
  kind,
  workspace,
  disabled,
  onReview,
  refresh,
}: Props & {
  kind: "members" | "invitations";
  disabled: boolean;
  onReview: (change: Review) => void;
}) {
  const pending = kind === "invitations";
  const [cursors, setCursors] = useState<string[]>([]);
  const [page, setPage] = useState<DirectoryPage | null>(null);
  const [failed, setFailed] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const recheck = useEffectEvent(refresh);
  useEffect(() => {
    let current = true;
    setFailed(false);
    setPage(null);
    async function load() {
      try {
        const response = await post("team/page", { kind, after: cursors.at(-1) ?? null }, workspace.view_id);
        const result: DirectoryPage = await response.json();
        if (current) setPage(result);
      } catch (error) {
        if (!current) return;
        setFailed(true);
        if (error instanceof Error && ["401", "409"].includes(error.message)) await recheck();
      }
    }
    void load();
    return () => {
      current = false;
    };
  }, [kind, cursors, workspace]);
  function move(next: string[]) {
    setCursors(next);
    heading.current?.focus();
  }
  return (
    <section aria-labelledby={kind}>
      <h3 id={kind} ref={heading} tabIndex={-1}>
        <Users />
        {pending ? "Pending invitations" : "Workspace directory"}
      </h3>
      <small role="status">
        {failed
          ? "Could not load this list."
          : !page
            ? "Loading…"
            : page.entries.length
              ? `Page ${cursors.length + 1} · ${page.entries.length} shown`
              : `No ${kind} on this page.`}
      </small>
      {failed && (
        <button className="secondary" onClick={() => move([...cursors])}>
          Retry
        </button>
      )}
      {page?.entries.map((item) => (
        <div className="entry" key={item.person}>
          <div>
            <strong>{roleNames[item.role_name]}</strong>
            <small>{item.person}</small>
            {item.expires_at && (
              <small>
                Pending until{" "}
                {new Date(item.expires_at).toLocaleString(undefined, {
                  timeZone: workspace.zone,
                  timeZoneName: "short",
                })}
              </small>
            )}
          </div>
          {!pending && workspace.capability === "workspace_owner" && assignable.includes(item.role_name) && (
            <button
              disabled={disabled || !workspace.fresh || workspace.service_phase === "grace"}
              onClick={() =>
                onReview({
                  action: "role",
                  person: item.person,
                  previous: item.role_name,
                  role: item.role_name,
                })
              }
            >
              Change role
            </button>
          )}
          {workspace.capability === "workspace_owner" && (pending || assignable.includes(item.role_name)) && (
            <button
              disabled={disabled || !workspace.fresh}
              onClick={() =>
                onReview({ action: pending ? "cancel" : "remove", person: item.person, role: item.role_name })
              }
            >
              <X />
              {pending ? "Cancel" : "Remove"}
            </button>
          )}
        </div>
      ))}
      <div className="pager">
        {cursors.length > 0 && (
          <button className="secondary" disabled={disabled} onClick={() => move(cursors.slice(0, -1))}>
            Previous {kind}
          </button>
        )}
        {page?.next && (
          <button
            className="secondary"
            disabled={disabled}
            onClick={() => {
              if (page.next) move([...cursors, page.next]);
            }}
          >
            Next {kind}
          </button>
        )}
      </div>
    </section>
  );
}

export function Team({ workspace, refresh }: Props) {
  const [person, setPerson] = useState(""),
    [role, setRole] = useState("readonly");
  const [review, setReview] = useState<Review | null>(null);
  const grace = workspace.service_phase === "grace";
  const full = workspace.controls?.seats !== undefined &&
    (workspace.controls.occupied ?? 0) >= workspace.controls.seats;
  const [invitationRevision, setInvitationRevision] = useState(0);
  const decision = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (review) decision.current?.focus();
  }, [review]);
  const { act, busy, message } = useAction(refresh);
  return (
    <section className="access team">
      <h2>Team & invitations</h2>
      {workspace.controls?.seats !== undefined && (
        <p role="status">
          {workspace.controls.occupied} of {workspace.controls.seats} seats used, including pending invitations.
          {full && " Cancel an invitation or free a seat before adding a member."}
        </p>
      )}
      <p>
        Use the verified directory ID. No email is sent. An invitation lasts 24 hours and requires the
        recipient’s verified acceptance.
      </p>
      {workspace.fresh ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!busy && !review && !full && !grace) setReview({ person, role, action: "invite" });
          }}
        >
          <label>
            Recipient ID
            <input
              required
              disabled={busy || !!review || grace}
              value={person}
              onChange={(e) => setPerson(e.target.value.trim())}
              maxLength={36}
              pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
              placeholder="Directory UUID"
            />
          </label>
          <label>
            Workspace role
            <select disabled={busy || !!review || grace} value={role} onChange={(e) => setRole(e.target.value)}>
              {assignable
                .filter((r) => r !== "admin" || workspace.capability === "workspace_owner")
                .map((r) => (
                  <option key={r} value={r}>
                    {roleNames[r]}
                  </option>
                ))}
            </select>
          </label>
          {role === "admin" && (
            <p>
              Administrators can manage everyday work and view developer history. They cannot remove members
              or change your integrations.
            </p>
          )}
          <button className="secondary" disabled={busy || !!review || full || grace}>
            <UserPlus />
            Review invite
          </button>
        </form>
      ) : (
        <p>Verify again to manage this team.</p>
      )}
      {review && (
        <div className="decision">
          <h3 ref={decision} tabIndex={-1}>
            {review.action === "role"
              ? "Change member role"
              : review.action === "invite"
                ? "Create invitation"
                : review.action === "remove"
                  ? "Remove member and end access"
                  : "Cancel invitation"}
            ?
          </h3>
          <p>
            {roleNames[review.action === "role" ? review.previous : review.role]} · {review.person}
          </p>
          {review.action === "role" && (
            <>
              <label>
                New role
                <select
                  disabled={busy}
                  value={review.role}
                  onChange={(e) => setReview({ ...review, role: e.target.value })}
                >
                  {assignable.map((r) => (
                    <option key={r} value={r}>
                      {roleNames[r]}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                Changing roles signs this member out, invalidates their visibility links and cancels
                invitations they sent. They must sign in again.
              </p>
              {review.role === "admin" && (
                <p>Administrators can manage contacts and deals, invite staff and view developer history.</p>
              )}
            </>
          )}
          <button
            className="primary"
            disabled={
              busy || !workspace.fresh || (grace && (review.action === "role" || review.action === "invite")) ||
              (review.action === "role" && review.role === review.previous)
            }
            onClick={() =>
              void act(async () => {
                if (review.action === "role") {
                  const { previous, role, person } = review;
                  await post("team/role", { previous, role, person }, workspace.view_id);
                } else await post("team", review, workspace.view_id);
                setReview(null);
                if (review.action === "invite") {
                  setInvitationRevision((n) => n + 1);
                  setPerson("");
                }
              }, "Team change recorded.")
            }
          >
            Confirm
          </button>{" "}
          <button className="secondary" disabled={busy} onClick={() => setReview(null)}>
            Back
          </button>
        </div>
      )}
      {message && <p role="status">{message}</p>}
      <Directory
        key={invitationRevision}
        kind="invitations"
        workspace={workspace}
        refresh={refresh}
        disabled={busy || !!review}
        onReview={setReview}
      />
      <Directory
        kind="members"
        workspace={workspace}
        refresh={refresh}
        disabled={busy || !!review}
        onReview={setReview}
      />
    </section>
  );
}

const dayLabel = (day: string) =>
  new Date(day).toLocaleDateString(undefined, { timeZone: "UTC", month: "short", day: "numeric" });
export function Trend({
  series,
  signins = false,
}: {
  series: { day: string; total: number }[];
  signins?: boolean;
}) {
  const gradient = useId();
  const title = signins ? "Daily sign-ins" : "Enquiry volume";
  const [mode, setMode] = useState<"Line" | "Bars">(signins ? "Bars" : "Line");
  const [index, setIndex] = useState<number | null>(null);
  const last = series.length - 1;
  const selected = Math.min(index ?? last, last);
  const row = series[selected]!;
  const peak = Math.max(1, ...series.map((s) => s.total));
  const x = (i: number) => ((i + 0.5) * 100) / series.length;
  const y = (n: number) => 100 - (n * 100) / peak;
  const points = series.map((r, i) => `${x(i)},${y(r.total)}`).join(" ");
  const ticks = series.length === 1 ? [0] : [0, Math.floor(last / 2), last];
  const total = series.reduce((n, r) => n + r.total, 0);
  function inspect(e: React.MouseEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    setIndex(Math.max(0, Math.min(last, Math.floor(((e.clientX - box.left) * series.length) / box.width))));
  }
  return (
    <section className="trend">
      <div className="line">
        <div>
          <h3>{title}</h3>
          <small>{signins ? "Last 7 days" : "Created per day"} · UTC</small>
        </div>
        <div className="switcher" role="group" aria-label={`${title} chart type`}>
          {(["Line", "Bars"] as const).map((type) => (
            <button key={type} aria-pressed={mode === type} onClick={() => setMode(type)}>
              {type === "Line" ? <ChartLine /> : <BarChart3 />}
              {type}
            </button>
          ))}
        </div>
      </div>
      {total === 0 ? (
        <p className="trend-empty">
          {signins ? "No sign-ins during this period." : "No enquiries match these filters."}
        </p>
      ) : (
        <>
          <output>
            {dayLabel(row.day)} ·{" "}
            <b>
              {row.total.toLocaleString()}{" "}
              {signins
                ? row.total === 1
                  ? "sign-in"
                  : "sign-ins"
                : row.total === 1
                  ? "enquiry"
                  : "enquiries"}
            </b>
          </output>
          <div className="trend-grid">
            <div className="scale" aria-hidden="true">
              <span>{peak.toLocaleString()}</span>
              <span>0</span>
            </div>
            <div
              className="plot"
              role="slider"
              aria-label={signins ? "Inspect daily sign-ins" : "Inspect daily enquiries"}
              tabIndex={0}
              aria-valuemin={1}
              aria-valuemax={series.length}
              aria-valuenow={selected + 1}
              aria-valuetext={`${dayLabel(row.day)}: ${row.total}`}
              onPointerMove={(e) => {
                if (e.pointerType === "mouse") inspect(e);
              }}
              onClick={inspect}
              onKeyDown={(e) => {
                const positions: Record<string, number> = {
                  ArrowRight: selected + 1,
                  ArrowUp: selected + 1,
                  ArrowLeft: selected - 1,
                  ArrowDown: selected - 1,
                  Home: 0,
                  End: last,
                };
                const pos = positions[e.key];
                if (pos !== undefined) {
                  e.preventDefault();
                  setIndex(Math.max(0, Math.min(last, pos)));
                }
              }}
            >
              {mode === "Line" && last > 0 && (
                <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
                  <defs>
                    <linearGradient id={gradient} x2="0" y2="1">
                      <stop stopColor="currentColor" stopOpacity=".23" />
                      <stop offset="1" stopColor="currentColor" stopOpacity=".01" />
                    </linearGradient>
                  </defs>
                  <polygon fill={`url(#${gradient})`} points={`${x(0)},100 ${points} ${x(last)},100`} />
                  <polyline
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                    vectorEffect="non-scaling-stroke"
                    strokeLinejoin="round"
                    points={points}
                  />
                </svg>
              )}
              {series.map((r, i) => (
                <i
                  key={r.day}
                  className={mode === "Line" ? "dot" : "bar"}
                  data-selected={selected === i}
                  style={{
                    left: `${x(i)}%`,
                    bottom: `${100 - y(r.total)}%`,
                    ...(mode === "Bars"
                      ? { bottom: 0, height: `${100 - y(r.total)}%`, width: `${60 / series.length}%` }
                      : {}),
                  }}
                />
              ))}
            </div>
            <div className="axis">
              {ticks.map((i) => (
                <span key={i}>{dayLabel(series[i]!.day)}</span>
              ))}
            </div>
          </div>
        </>
      )}
    </section>
  );
}

export function Dashboard({ workspace }: { workspace: Access }) {
  const stats = workspace.analytics;
  const money = (n: string) =>
    new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(Number(n) / 100);
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(Date.parse(workspace.as_of) - (6 - index) * 86400000);
    const row = workspace.summary.find((r) => r.day === date.toISOString().slice(0, 10));
    return {
      day: date.toISOString().slice(0, 10),
      signins: row?.signins ?? 0,
      changes: row?.changes ?? 0,
    };
  });

  return (
    <section className="access overview">
      <div className="line">
        <h2>Access overview</h2>
        <small>7 days · UTC</small>
      </div>
      <p>
        {["admin", "workspace_owner"].includes(workspace.capability) ? "Workspace activity" : "Your activity"}{" "}
        · Updated{" "}
        {new Date(workspace.as_of).toLocaleTimeString(undefined, {
          timeZone: workspace.zone,
          timeZoneName: "short",
        })}
      </p>
      <div className="totals">
        <div>
          <small>Sign-ins</small>
          <b>{days.reduce((n, d) => n + d.signins, 0)}</b>
        </div>
        <div>
          <small>Profile edits</small>
          <b>{days.reduce((n, d) => n + d.changes, 0)}</b>
        </div>
      </div>
      <Trend signins series={days.map((d) => ({ day: d.day, total: d.signins }))} />
      <details className="signin-data">
        <summary>Daily activity table</summary>
        <table aria-label="Daily access activity in UTC">
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Sign-ins</th>
              <th scope="col">Profile edits</th>
            </tr>
          </thead>
          <tbody>
            {days.map((d) => (
              <tr key={d.day}>
                <th scope="row">{dayLabel(d.day)}</th>
                <td>{d.signins}</td>
                <td>{d.changes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
      {workspace.pipeline && (
        <p>
          Open enquiries:{" "}
          <strong>{(workspace.pipeline.new ?? 0) + (workspace.pipeline.qualified ?? 0)}</strong>
          {workspace.capability === "sales_agent"
            ? " assigned to you"
            : ["readonly", "supervisor"].includes(workspace.capability)
              ? " in your team"
              : " across the workspace"}
        </p>
      )}
      {stats && (
        <>
          <h3>Deal pipeline</h3>
          <p>
            {stats.contacts} contacts with visible enquiries · {stats.urgent} high priority open enquiries
          </p>
          <div className="deal-strip">
            {(["open", "proposal", "won", "lost"] as const).map((stage) => (
              <div key={stage}>
                <strong>{stats[stage]}</strong>
                <small>{stage}</small>
              </div>
            ))}
          </div>
          <p>
            Open value {money(stats.forecast)} · Won value {money(stats.won_value)}
          </p>
        </>
      )}
      <p>Conversation and revenue data unavailable. No channels are connected.</p>
    </section>
  );
}
export type { Access };
