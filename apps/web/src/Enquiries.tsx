import { useRef, useEffect, useEffectEvent, useState } from "react";
import { Plus, Search, ArrowRight, RefreshCw, List, Columns3, CalendarDays } from "lucide-react";
import { DealPanel, type DirectoryPosition } from "./Product";
import { post, type Access } from "./Access";

const layouts = [
  ["List", List],
  ["Kanban", Columns3],
  ["Timeline", CalendarDays],
] as const;
const stages = { new: "New", qualified: "Qualified", closed: "Closed" };
type Stage = keyof typeof stages;
type Item = {
  id: string;
  reference: string;
  label: string;
  interest: string;
  priority: string;
  stage: Stage;
  deal_stage: string | null;
  value_minor: number | null;
  mine: boolean;
  assigned: string;
  current_owner: boolean;
  created_at: string;
};
type Page = { entries: Item[]; next: string | null };
export type QueueFilter = {
  directory?: DirectoryPosition;
  newFor?: string;
  reference?: string;
  days?: number;
  priority?: string;
  phase?: string;
  deal?: string;
};
type Props = {
  backToContact: () => void;
  filter: QueueFilter;
  workspace: Access;
  refresh: () => Promise<void>;
  zone: string;
};
const initial = {
  reference: "",
  label: "",
  interest: "",
  priority: "normal",
  assigned: "",
};
const firstPage = {
  reference: "",
  days: 0,
  priority: "",
  deal: "",
  term: "",
  phase: "",
  history: [] as string[],
};

export function Enquiries({ workspace, refresh, zone, filter, backToContact }: Props) {
  const [layout, setLayout] = useState<(typeof layouts)[number][0]>("List");
  const [deal, setDeal] = useState<Item | null>(null);
  const dealTrigger = useRef<HTMLButtonElement>(null);
  const reload = useRef<HTMLButtonElement>(null);
  const masked = workspace.capability === "readonly";
  const team = masked || workspace.capability === "supervisor";
  const manager = ["admin", "workspace_owner"].includes(workspace.capability);
  const [draft, setDraft] = useState(() => manager && filter.newFor && filter.reference
    ? { ...initial, reference: filter.reference, label: filter.newFor }
    : initial);
  const [operation, setOperation] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState(() => {
    const { directory, newFor, ...selection } = filter;
    return { ...firstPage, ...selection };
  });
  const [page, setPage] = useState<Page | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<Item | null>(null);
  const [message, setMessage] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const checkAccess = useEffectEvent(() => void refresh());
  useEffect(() => {
    // Wait for the workspace readback instead of fetching once per state change.
    if (busy) return;
    let current = true;
    // Never carry a stage confirmation over to a different snapshot.
    setConfirm(null);
    setFailed(false);
    setPage(null);
    post(
      "enquiries/page",
      {
        reference: query.reference || null,
        days: query.days || null,
        priority: query.priority || null,
        term: query.term,
        phase: query.phase || null,
        deal: query.deal || null,
        after: query.history.at(-1) ?? null,
      },
      workspace.view_id,
    )
      .then((r) => r.json())
      .then((data) => {
        if (current) {
          setPage(data);
          setDeal((prev) => (prev ? (data.entries.find((row: Item) => row.id === prev.id) ?? null) : null));
        }
      })
      .catch((error) => {
        if (!current) return;
        setDeal(null);
        setFailed(true);
        if (error instanceof Error && ["401", "409"].includes(error.message)) checkAccess();
      });
    return () => {
      current = false;
    };
  }, [query, workspace.view_id, workspace.as_of, busy]);
  function changeQuery(next: typeof query) {
    setPage(null);
    setDeal(null);
    setConfirm(null);
    setQuery(next);
  }
  function reset() {
    setDraft(initial);
    setOperation("");
    setUncertain(false);
  }
  const grace = workspace.service_phase === "grace";
  async function save(item?: Item) {
    if (busy || !workspace.fresh || grace) return;
    setBusy(true);
    setMessage("");
    try {
      if (item) {
        await post("enquiries/advance", { id: item.id, previous: item.stage }, workspace.view_id);
        setMessage(item.stage === "new" ? "Enquiry qualified." : "Enquiry closed.");
      } else {
        await post(
          "enquiries",
          {
            ...draft,
            reference: draft.reference.trim().toUpperCase(),
            assigned: draft.assigned.trim() || null,
            operation,
          },
          workspace.view_id,
        );
        reset();
        setMessage("Enquiry recorded.");
        setSearch("");
        const sameContact = draft.reference.trim().toUpperCase() === query.reference;
        changeQuery({ ...firstPage, reference: sameContact ? query.reference : "" });
      }
      setPage(null);
    } catch (error) {
      const code = error instanceof Error ? error.message : "";
      if (code === "422") setMessage("Check the contact code, name, interest and optional sales agent ID.");
      else if (code === "409")
        setMessage(
          "Record or access changed. Check the contact code, matching name, assignment and current stage.",
        );
      else if (code === "429") setMessage("Capacity reached. Check contact usage and request limits.");
      else if (code === "403" || code === "401") setMessage("Verify your access again.");
      else {
        if (!item) setUncertain(true);
        setMessage(
          item
            ? "Change not confirmed. Check the latest stage."
            : "Save not confirmed. Check the list or retry this exact enquiry.",
        );
      }
    } finally {
      setConfirm(null);
      await refresh();
      setBusy(false);
    }
  }
  const filtered = !!(query.phase || query.deal || query.term || query.priority || query.reference || query.days);
  const next = page?.next;
  const disabled = busy || !workspace.fresh || grace;
  function card(row: Item) {
    return (
      <article key={row.id} className="enquiry">
        <div className="line">
          <strong>{row.label}</strong>
          <span className="count">{stages[row.stage]}</span>
        </div>
        <small>
          {!masked && `${row.reference} · `}
          {new Date(row.created_at).toLocaleDateString(undefined, {
            timeZone: zone,
          })}
        </small>
        <p>
          {row.priority === "high" && <b>High priority · </b>}
          {row.interest}
        </p>
        {row.deal_stage && (
          <p>
            Deal · {row.deal_stage} ·{" "}
            {new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(
              row.value_minor! / 100,
            )}
          </p>
        )}
        {!masked && (
          <small>Owner: {!row.current_owner ? "Assignment expired" : row.mine ? "You" : row.assigned}</small>
        )}
        {!masked && (
          <button
            className="link"
            disabled={busy || !!confirm || !!operation}
            ref={deal?.id === row.id ? dealTrigger : undefined}
            onClick={() => setDeal(row)}
          >
            Deal & history
          </button>
        )}
        {!team &&
          (row.deal_stage === "open" || row.deal_stage === "proposal" ? (
            <p>Finish the deal before closing this enquiry.</p>
          ) : (
            row.stage !== "closed" && (
              <button
                className="link"
                disabled={disabled || !!confirm || !!operation}
                onClick={() => {
                  setMessage("");
                  setDeal(null);
                  setConfirm(row);
                }}
              >
                {row.stage === "new" ? "Qualify" : "Close enquiry"} <ArrowRight />
              </button>
            )
          ))}
      </article>
    );
  }
  return (
    <div className="pipeline access">
      <section className="card">
        <div className="line">
          <h2>{manager ? "Workspace enquiries" : team ? "Team enquiries" : "Assigned to you"}</h2>
          <button
            className="icon"
            disabled={busy}
            ref={reload}
            aria-label="Refresh enquiries"
            onClick={() => void refresh()}
          >
            <RefreshCw />
          </button>
        </div>
        {manager && filter.directory && (
          <button
            className="link"
            disabled={busy || !!operation || !!confirm || !!deal}
            onClick={backToContact}
          >
            Back to contact · {filter.directory.reference}
          </button>
        )}
        <div className="switcher layouts" role="group" aria-label="Pipeline view">
          {layouts.map(([view, Icon]) => (
            <button key={view} aria-pressed={layout === view} onClick={() => setLayout(view)}>
              <Icon />
              {view}
            </button>
          ))}
        </div>
        {layout !== "List" && (
          <small>
            {layout === "Kanban" ? "Grouped by stage" : `Created date · ${zone}`} · Current page only
          </small>
        )}
        {workspace.agents && (
          <datalist id="eligible-sales">
            {workspace.agents.map((id) => (
              <option key={id} value={id} />
            ))}
          </datalist>
        )}
        {query.reference && <p>Contact history · {query.reference}</p>}
        {query.days > 0 && (
          <p>
            Created in the last {query.days} {query.days === 1 ? "day" : "days"} · UTC ·{" "}
            {query.priority || "All"} priorities
          </p>
        )}
        {filtered && (
          <small>Stage counters show all visible records. The list below uses your filters.</small>
        )}
        <div className="stages">
          {(Object.keys(stages) as Stage[]).map((key) => (
            <button
              key={key}
              disabled={busy}
              aria-pressed={query.phase === key}
              onClick={() =>
                changeQuery({
                  ...query,
                  phase: query.phase === key ? "" : key,
                  deal: "",
                  history: [],
                })
              }
            >
              <b>{workspace.pipeline?.[key] ?? 0}</b>
              {stages[key]}
            </button>
          ))}
        </div>
        {!masked && workspace.analytics && (
          <div className="deal-strip" role="group" aria-label="Filter by deal stage">
            {(["open", "proposal", "won", "lost"] as const).map((stage) => (
              <button
                key={stage}
                aria-pressed={query.deal === stage}
                disabled={busy}
                onClick={() =>
                  changeQuery({ ...query, phase: "", history: [], deal: query.deal === stage ? "" : stage })
                }
              >
                <strong>{workspace.analytics?.[stage]}</strong>
                {stage}
              </button>
            ))}
          </div>
        )}
        {!masked && (
          <form
            className="lookup"
            onSubmit={(e) => {
              e.preventDefault();
              changeQuery({ ...query, term: search.trim(), history: [] });
            }}
          >
            <input
              type="search"
              aria-label="Search enquiries"
              placeholder="Name, code or interest"
              maxLength={80}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button className="secondary" disabled={busy} aria-label="Run search">
              <Search />
            </button>
          </form>
        )}
        {!masked && (
          <div className="pipeline-filters">
            <label>
              Filter priority
              <select
                value={query.priority}
                disabled={busy}
                onChange={(e) => changeQuery({ ...query, priority: e.target.value, history: [] })}
              >
                <option value="">All priorities</option>
                <option value="high">High priority</option>
                <option value="normal">Normal priority</option>
              </select>
            </label>
            <label>
              Created (UTC)
              <select
                value={query.days}
                disabled={busy}
                onChange={(e) => changeQuery({ ...query, days: Number(e.target.value), history: [] })}
              >
                <option value={0}>Any time</option>
                <option value={1}>Today</option>
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days</option>
              </select>
            </label>
          </div>
        )}
        {query.term && <small className="applied-term">Results for “{query.term}”</small>}
        {filtered && (
          <button
            className="link"
            disabled={busy}
            onClick={() => {
              setSearch("");
              changeQuery({ ...firstPage });
            }}
          >
            Clear filters
          </button>
        )}
        <p role="status">
          {failed
            ? "Unable to load enquiries. Refresh to try again."
            : !page
              ? "Loading enquiries…"
              : page.entries.length
                ? `Page ${query.history.length + 1} · ${page.entries.length} shown`
                : filtered
                  ? "No matching enquiries."
                  : "No enquiries on this page."}
        </p>
        {failed && (
          <button className="secondary" disabled={busy} onClick={() => changeQuery({ ...query })}>
            Retry list
          </button>
        )}
        {page &&
          page.entries.length > 0 &&
          (layout === "Kanban" ? (
            <div className="kanban">
              {(Object.keys(stages) as Stage[]).map((stage) => {
                const rows = page.entries.filter((row) => row.stage === stage);
                return (
                  <section key={stage} aria-label={`${stages[stage]} enquiries`}>
                    <h3>
                      {stages[stage]} <span>{rows.length}</span>
                    </h3>
                    {rows.length ? rows.map(card) : <small>None on this page</small>}
                  </section>
                );
              })}
            </div>
          ) : layout === "Timeline" ? (
            <ol className="creation-line" aria-label="Enquiries by creation time">
              {[...page.entries]
                .sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at))
                .map((row) => (
                  <li key={row.id}>
                    <time dateTime={row.created_at}>
                      {new Date(row.created_at).toLocaleString(undefined, {
                        timeZone: zone,
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}
                    </time>
                    {card(row)}
                  </li>
                ))}
            </ol>
          ) : (
            page.entries.map(card)
          ))}
        <div className="line">
          {!!query.history.length && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => changeQuery({ ...query, history: query.history.slice(0, -1) })}
            >
              Previous
            </button>
          )}
          {next && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => changeQuery({ ...query, history: [...query.history, next] })}
            >
              Next
            </button>
          )}
        </div>
      </section>
      {deal ? (
        <DealPanel
          key={deal.id}
          workspace={workspace}
          refresh={refresh}
          id={deal.id}
          label={deal.label}
          close={() => {
            (dealTrigger.current ?? reload.current)?.focus();
            setDeal(null);
          }}
        />
      ) : (
        <section className="card">
          {message && (
            <p className="notice" role="status">
              {message}
            </p>
          )}
          {grace ? (
            <p>Enquiries are read-only until renewal. You can still search and review existing work.</p>
          ) : !workspace.fresh && <p>Verify again before changing enquiries.</p>}
          {confirm ? (
            <div className="decision">
              <h2>{confirm.stage === "new" ? "Qualify enquiry?" : "Close enquiry?"}</h2>
              <p>
                {confirm.label} · {confirm.interest}
              </p>
              <p>This moves the stage forward. No message will be sent.</p>
              <div className="line">
                <button className="secondary" disabled={busy} autoFocus onClick={() => setConfirm(null)}>
                  Back
                </button>
                <button className="primary" disabled={disabled} onClick={() => void save(confirm)}>
                  Confirm stage
                </button>
              </div>
            </div>
          ) : manager ? (
            <>
              <h2>New enquiry</h2>
              {!grace && <p>Use the same code and name for a returning contact. Synthetic records only.</p>}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (disabled) return;
                  if (!operation) {
                    setMessage("");
                    setOperation(crypto.randomUUID());
                  } else void save();
                }}
              >
                <fieldset disabled={!!operation || disabled}>
                  <label>
                    Contact code
                    <input
                      required
                      maxLength={32}
                      pattern="[a-zA-Z0-9][a-zA-Z0-9_\-]{0,31}"
                      placeholder="Unique code"
                      value={draft.reference}
                      onChange={(e) => setDraft({ ...draft, reference: e.target.value })}
                    />
                  </label>
                  <label>
                    Contact name
                    <input
                      required
                      maxLength={80}
                      value={draft.label}
                      onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                    />
                  </label>
                  <label>
                    Interest
                    <input
                      autoFocus={!!filter.newFor && draft.interest === ""}
                      required
                      maxLength={160}
                      value={draft.interest}
                      onChange={(e) => setDraft({ ...draft, interest: e.target.value })}
                    />
                  </label>
                  <label>
                    Priority
                    <select
                      value={draft.priority}
                      onChange={(e) => setDraft({ ...draft, priority: e.target.value })}
                    >
                      <option value="normal">Normal</option>
                      <option value="high">High</option>
                    </select>
                  </label>
                  <label>
                    Sales agent ID (optional)
                    <input
                      list="eligible-sales"
                      placeholder="Assign to me"
                      disabled={!!workspace.desk && !workspace.desk.rights.includes("assign")}
                      value={draft.assigned}
                      onChange={(e) => setDraft({ ...draft, assigned: e.target.value })}
                    />
                  </label>
                </fieldset>
                {operation && (
                  <>
                    <p>
                      Save as a separate enquiry? This records the details above without contacting anyone.
                    </p>
                    <button
                      className="secondary"
                      type="button"
                      disabled={busy}
                      onClick={() => (uncertain ? reset() : setOperation(""))}
                    >
                      {uncertain ? "Discard draft" : "Edit details"}
                    </button>
                  </>
                )}
                <button
                  className="primary"
                  type="submit"
                  disabled={disabled || !draft.label.trim() || !draft.interest.trim()}
                >
                  <Plus />
                  {operation ? (uncertain ? "Retry same enquiry" : "Save enquiry") : "Review enquiry"}
                </button>
              </form>
            </>
          ) : team ? (
            <>
              <h2>Team scope</h2>
              <p>
                {masked
                  ? "Only masked records are visible. Changes and exports are unavailable."
                  : "Reassign within your authorized team from Deal & history."}
              </p>
            </>
          ) : (
            <>
              <h2>Your pipeline</h2>
              <p>
                Only enquiries currently assigned to you appear here. Qualify a new enquiry, then close it
                when follow-up is complete.
              </p>
            </>
          )}
        </section>
      )}
    </div>
  );
}
