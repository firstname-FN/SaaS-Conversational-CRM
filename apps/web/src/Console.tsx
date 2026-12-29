import { useState } from "react";
import { ArrowRight, BarChart3, CircleCheck, Clock3, KeyRound, Webhook, Inbox, Trash2 } from "lucide-react";
import { Trend, type Access } from "./Access";
import { useRecord, useRequest } from "./Product";
import type { QueueFilter } from "./Enquiries";

type Props = { workspace: Access; refresh: () => Promise<void> };
const stamp = (at: string, zone: string) =>
  new Date(at).toLocaleString(undefined, { timeZone: zone, timeZoneName: "short" });

type Day = { day: string; total: number; waiting: number; qualified: number; won: number };
function StageMix({ series }: { series: Day[] }) {
  const sum = (key: "total" | "waiting" | "qualified") => series.reduce((n, r) => n + r[key], 0);
  const total = sum("total"),
    waiting = sum("waiting"),
    qualified = sum("qualified");
  const split = (100 * waiting) / (total || 1),
    end = (100 * (waiting + qualified)) / (total || 1);
  return (
    <section className="mix">
      <h3>By stage</h3>
      <small>Current status of these enquiries</small>
      <div
        className="ring"
        aria-hidden="true"
        style={{
          background: total
            ? `conic-gradient(#1763cc ${split}%,#0d8973 ${split}% ${end}%,#8493ad ${end}%)`
            : undefined,
        }}
      >
        <div>
          <strong>{total.toLocaleString()}</strong>
          <small>Total</small>
        </div>
      </div>
      <dl>
        {[
          ["New", waiting],
          ["Qualified", qualified],
          ["Closed", total - waiting - qualified],
        ].map(([label, n]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{n!.toLocaleString()}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Executive({
  workspace: w,
  open,
}: {
  workspace: Access;
  open: (filter: QueueFilter) => void;
}) {
  const [days, setDays] = useState(7);
  const [priority, setPriority] = useState("");
  if (!w.intake) return null;
  const series = Array.from({ length: days }, (_, i) => {
    const day = new Date(Date.parse(w.as_of) - (days - 1 - i) * 86400000).toISOString().slice(0, 10);
    const entries = w.intake!.filter((r) => r.day === day && (!priority || r.priority === priority));
    return {
      day,
      total: entries.reduce((a, b) => a + b.total, 0),
      waiting: entries.reduce((a, b) => a + b.waiting, 0),
      qualified: entries.reduce((a, b) => a + b.qualified, 0),
      won: entries.reduce((a, b) => a + b.won, 0),
    };
  });
  const cards = [
    ["total", "Enquiries", Inbox],
    ["waiting", "Awaiting review", Clock3],
    ["qualified", "Qualified", BarChart3],
    ["won", "Deals won", CircleCheck],
  ] as const;
  return (
    <section className="executive access" aria-label="Enquiry report">
      <div className="line filters">
        <div>
          <h2>Enquiry performance</h2>
          <small>Created in period · UTC · Current stages</small>
        </div>
        <label>
          Period
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={1}>Today</option>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
          </select>
        </label>
        <label>
          Priority
          <select value={priority} onChange={(e) => setPriority(e.target.value)}>
            <option value="">All priorities</option>
            <option value="high">High</option>
            <option value="normal">Normal</option>
          </select>
        </label>
      </div>
      <div className="statgrid" aria-live="polite">
        {cards.map(([key, title, Icon]) => (
          <button
            className="card"
            key={key}
            onClick={() =>
              open({
                days,
                priority,
                phase: key === "waiting" ? "new" : key === "qualified" ? "qualified" : "",
                deal: key === "won" ? "won" : "",
              })
            }
          >
            <Icon aria-hidden="true" />
            <span>{title}</span>
            <strong>{series.reduce((n, row) => n + row[key], 0)}</strong>
            <small>
              View list <ArrowRight size={14} />
            </small>
          </button>
        ))}
      </div>
      <div className="card volume">
        <div className="report-charts">
          <Trend series={series} />
          <StageMix series={series} />
        </div>
        <details>
          <summary>Daily data table</summary>
          <table>
            <caption>Enquiries created by day (UTC). Won deals may also be qualified.</caption>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Total</th>
                <th scope="col">New</th>
                <th scope="col">Qualified</th>
                <th scope="col">Won</th>
              </tr>
            </thead>
            <tbody>
              {series.map((row) => (
                <tr key={row.day}>
                  <th scope="row">{row.day}</th>
                  <td>{row.total}</td>
                  <td>{row.waiting}</td>
                  <td>{row.qualified}</td>
                  <td>{row.won}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </div>
    </section>
  );
}

type Brand = { units: string[]; agency: string; slug: string; revision: number };
type Kind = "key" | "hook";
type Client = {
  id: string;
  kind: Kind;
  label: string;
  scope: string;
  target: string;
  state: string;
  revision: number;
  attempts: number;
  mine: boolean;
  expires: string;
};
type ConsoleData = {
  brand: Brand;
  clients: Client[];
  log: { sequence_no: number; outcome: string; recorded: string; client: string | null }[];
};
const options = { key: ["pipeline:read", "totals:read"], hook: ["enquiry.created", "deal.won"] } as const;

function Branding({ props, brand }: { props: Props; brand: Brand }) {
  const { workspace: w } = props;
  const { run, blocked, feedback } = useRequest(props);
  const [agency, setAgency] = useState(brand.agency),
    [slug, setSlug] = useState(brand.slug),
    [drafts, setDrafts] = useState(brand.units.join(", ")),
    [review, setReview] = useState(false);
  const units = drafts.trim() ? drafts.split(",").map((x) => x.trim().toLowerCase()) : [];
  const invalid =
    units.length > 8 ||
    new Set(units).size !== units.length ||
    units.some((x) => !agency.trim() || x === slug || !/^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$/.test(x));
  const owner = w.capability === "workspace_owner";
  return (
    <div className="pipeline product access">
      <section className="card">
        <h2>Agency identity</h2>
        <p>Workspace only · Version {brand.revision}. No parent or client access is granted.</p>
        {feedback}
        {!owner && <p>Only the owner can edit agency settings.</p>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!review) setReview(true);
            else
              void run(
                "console/brand",
                { agency: agency.trim(), slug, units, revision: brand.revision },
                "Identity saved.",
              );
          }}
        >
          <fieldset disabled={!owner || blocked || review}>
            <label>
              Agency display name
              <input
                maxLength={48}
                value={agency}
                pattern="[A-Za-z0-9][A-Za-z0-9 \-]{0,47}"
                onChange={(e) => setAgency(e.target.value)}
              />
            </label>
            <label>
              Preview subdomain
              <input
                value={slug}
                placeholder="studio"
                maxLength={32}
                pattern="[a-z0-9][a-z0-9\-]{0,30}[a-z0-9]"
                onChange={(e) => setSlug(e.target.value.toLowerCase().trim())}
              />
            </label>
            <label>
              Subaccount drafts
              <input
                maxLength={270}
                value={drafts}
                onChange={(e) => setDrafts(e.target.value)}
                aria-invalid={invalid}
                aria-describedby="unit-help"
                placeholder="east, west"
              />
            </label>
          </fieldset>
          <small id="unit-help">
            Enter up to eight unique comma-separated aliases under a named agency. Use 2–32 letters, digits or
            internal hyphens per alias. Clear all fields to reset.
          </small>
          {invalid && (
            <p role="alert">
              Use distinct aliases, different from the preview subdomain, and enter an agency name.
            </p>
          )}
          {review && (
            <button autoFocus type="button" className="secondary" onClick={() => setReview(false)}>
              Edit identity
            </button>
          )}
          {owner && (
            <button
              className="primary"
              disabled={
                blocked ||
                invalid ||
                (agency.trim() === brand.agency && slug === brand.slug && units.join() === brand.units.join())
              }
            >
              {review ? "Save identity" : "Review identity"}
            </button>
          )}
        </form>
      </section>
      <section className="card">
        <h2>White-label preview</h2>
        <div className="decision">
          <strong>{agency.trim() || "OmniFlow"}</strong>
          <p>{slug ? slug + ".test" : "Default workspace"}</p>
        </div>
        {!!units.length && !invalid && (
          <>
            <h3>Planned subaccounts</h3>
            <ul>
              {units.map((u) => (
                <li key={u}>{u} · Not provisioned</li>
              ))}
            </ul>
          </>
        )}
        <p>DNS ownership · Not verified</p>
        <p>TLS certificate · Not issued</p>
        <small>Preview only. The trusted sign-in origin stays unchanged.</small>
      </section>
    </div>
  );
}

function RequestForm({ kind, props }: { kind: Kind; props: Props }) {
  const { run, blocked, feedback } = useRequest(props);
  const [label, setLabel] = useState(""),
    [scope, setScope] = useState<string>(options[kind][0]),
    [days, setDays] = useState(7),
    [target, setTarget] = useState(kind === "key" ? "none" : "local-receipt"),
    [review, setReview] = useState(false);
  return (
    <section className="card">
      <h2>{kind === "key" ? "Create API key" : "Add destination"}</h2>
      <p>Review the settings and activate the simulation yourself. No second approval is needed.</p>
      {feedback}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!review) setReview(true);
          else
            void run(
              "console/request",
              { kind, label: label.trim(), scope, days, target },
              "Simulation activated.",
              () => {
                setReview(false);
                setLabel("");
              },
            );
        }}
      >
        <fieldset disabled={blocked || review}>
          <label>
            Client label
            <input
              required
              pattern="[A-Za-z0-9][A-Za-z0-9 \-]{0,35}"
              maxLength={36}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </label>
          <label>
            {kind === "key" ? "Read scope" : "Synthetic event"}
            <select value={scope} onChange={(e) => setScope(e.target.value)}>
              {options[kind].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          {kind === "hook" && (
            <label>
              Local destination
              <select value={target} onChange={(e) => setTarget(e.target.value)}>
                <option value="local-receipt">Receipt simulator</option>
                <option value="local-rejection">Rejection simulator</option>
              </select>
            </label>
          )}
          <label>
            Lifetime
            <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
              {[1, 7, 30].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? "day" : "days"}
                </option>
              ))}
            </select>
          </label>
        </fieldset>
        <small>
          Choose only the access and lifetime you need. Lifetime starts at submission. 10 local checks per
          record, up to 50 saved records.
          {kind === "key"
            ? " To rotate, create and test a replacement, then revoke the old key. Revoke immediately if compromised."
            : " To change the event or destination, revoke and create a replacement."}
        </small>
        {review && (
          <button autoFocus className="secondary" type="button" onClick={() => setReview(false)}>
            Edit settings
          </button>
        )}
        <button className="primary" disabled={blocked || !label.trim()}>
          {review ? "Activate simulation" : "Review settings"}
        </button>
      </form>
    </section>
  );
}

function ClientRow({ item, props, log }: { item: Client; props: Props; log: ConsoleData["log"] }) {
  const { run, blocked, feedback } = useRequest(props);
  const [action, setAction] = useState("");
  const [probe, setProbe] = useState(item.scope);
  const zone = props.workspace.zone;
  const owns = props.workspace.capability === "workspace_owner" && item.mine;
  const active = item.state === "active" || item.state === "approved";
  const removable = item.kind === "key" && item.state === "revoked" && owns;
  const history = log.filter((r) => r.client === item.id);
  return (
    <article className="client">
      <div className="line">
        <strong>{item.label}</strong>
        <span className="count">{item.state}</span>
      </div>
      <small>
        {item.scope} {item.kind === "hook" && ` · ${item.target}`} ·{" "}
        {item.mine ? "Created by you" : "Created by workspace owner"}
      </small>
      <small>
        Expires {stamp(item.expires, zone)} · {item.attempts}/10 checks
      </small>
      {history[0] && <p role="status">Latest result · {history[0].outcome}</p>}
      <details>
        <summary>{item.kind === "hook" ? "Delivery history" : "Access history"}</summary>
        <small>Record ID · {item.id}</small>
        <small>From the latest 100 developer events across this workspace.</small>
        {history.length === 0 && <p>No matching events in this window.</p>}
        {history.map((r) => (
          <p key={r.sequence_no}>
            {r.outcome}
            <small>{stamp(r.recorded, zone)}</small>
          </p>
        ))}
      </details>
      {feedback}
      {action ? (
        <div className="decision">
          <strong>
            Confirm {action} · {item.label}?
          </strong>
          <p>
            {item.scope} · Revision {item.revision}. No external access.
          </p>
          {action === "test" && item.kind === "key" && (
            <label>
              Simulated request
              <select value={probe} onChange={(e) => setProbe(e.target.value)}>
                {options.key.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
          )}
          {action === "delete" && (
            <p>
              This permanently removes the revoked key from inventory. Audit events are retained. This cannot
              be undone.
            </p>
          )}
          {action === "pause" && <p>To resume, revoke this destination and create a new destination.</p>}
          <div className="line">
            <button autoFocus className="secondary" onClick={() => setAction("")}>
              Back
            </button>
            <button
              className={action === "delete" ? "primary danger" : "primary"}
              disabled={blocked}
              onClick={() =>
                action === "delete"
                  ? void run(
                      "console/key",
                      { id: item.id, revision: item.revision },
                      "Key deleted.",
                      () => setAction(""),
                      "DELETE",
                    )
                  : void run(
                      "console/decision",
                      {
                        id: item.id,
                        revision: item.revision,
                        action,
                        ...(action === "test" && item.kind === "key" ? { probe } : {}),
                      },
                      "Decision recorded.",
                      () => setAction(""),
                    )
              }
            >
              Confirm {action}
            </button>
          </div>
        </div>
      ) : (
        <div className="line">
          {removable && (
            <button className="secondary remove-key" disabled={blocked} onClick={() => setAction("delete")}>
              <Trash2 /> Delete key
            </button>
          )}
          {owns && active && item.attempts < 10 && (
            <button disabled={blocked} className="secondary" onClick={() => setAction("test")}>
              {item.kind === "key" ? "Check scope" : "Simulate event"}
            </button>
          )}
          {owns && active && item.kind === "hook" && (
            <button className="secondary" disabled={blocked} onClick={() => setAction("pause")}>
              Pause
            </button>
          )}
          {owns && (active || item.state === "pending" || item.state === "paused") && (
            <button disabled={blocked} className="link" onClick={() => setAction("revoke")}>
              Revoke
            </button>
          )}
        </div>
      )}
    </article>
  );
}

export function Console(props: Props & { branding: boolean }) {
  const { data, loading } = useRecord<ConsoleData>("console/state", {}, props);
  const [tab, setTab] = useState<Kind | "history">("key");
  if (!data)
    return (
      <section className="card">
        {loading}
        <button className="secondary" onClick={() => void props.refresh()}>
          Check access
        </button>
      </section>
    );
  if (props.branding) return <Branding key={data.brand.revision} props={props} brand={data.brand} />;
  const entries = data.clients.filter((item) => item.kind === tab);
  return (
    <div className="console">
      <div className="switcher" role="group" aria-label="Developer views">
        <button aria-pressed={tab === "key"} onClick={() => setTab("key")}>
          <KeyRound />
          API keys
        </button>
        <button aria-pressed={tab === "hook"} onClick={() => setTab("hook")}>
          <Webhook />
          Webhooks
        </button>
        <button aria-pressed={tab === "history"} onClick={() => setTab("history")}>
          Review log
        </button>
      </div>
      <p className="notice">
        Local simulation only. No working secrets, real URLs, network calls or customer payloads.
      </p>
      {tab === "history" ? (
        <section className="card product">
          <h2>Latest 100 console events</h2>
          {!data.log.length && <p>No recorded events.</p>}
          {data.log.map((r) => (
            <div key={r.sequence_no} className="entry">
              <div>
                <strong>
                  {r.client
                    ? (data.clients.find((c) => c.id === r.client)?.label ??
                      `Deleted key · ${r.client.slice(0, 8)}`)
                    : "Agency identity"}{" "}
                  · {r.outcome}
                </strong>
                <small>{stamp(r.recorded, props.workspace.zone)}</small>
              </div>
            </div>
          ))}
        </section>
      ) : (
        <div className="pipeline product access">
          <section className="card">
            <div className="line">
              <h2>{tab === "key" ? "API key inventory" : "Webhook destinations"}</h2>
              <button className="secondary" onClick={() => void props.refresh()}>
                Refresh
              </button>
            </div>
            {tab === "hook" && (
              <p>Workspace owners and administrators can open Delivery history under each destination.</p>
            )}
            {!entries.length && <p>No {tab === "key" ? "keys" : "destinations"} yet.</p>}
            {entries.map((item) => (
              <ClientRow
                key={`${item.id}:${item.revision}:${item.state}`}
                item={item}
                props={props}
                log={data.log}
              />
            ))}
          </section>
          {props.workspace.capability === "workspace_owner" ? (
            <RequestForm key={tab} kind={tab} props={props} />
          ) : (
            <section className="card">
              <h2>View only</h2>
              <p>
                You can inspect this workspace’s history. Only the owner who created a simulation can change
                it.
              </p>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
