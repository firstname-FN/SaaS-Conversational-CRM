import { useRef, useEffect, useState, useEffectEvent } from "react";
import { ArrowRight, ChevronLeft, Plus, Search, ShieldCheck, X } from "lucide-react";
import { post, sendJson, type Access } from "./Access";

export type DirectoryPosition = { term: string; history: string[]; reference: string };
type Props = { onHistory?: (reference: string, name?: string) => void; workspace: Access; refresh: () => Promise<void> };
type Control = NonNullable<Access["controls"]>;
type Summary = {
  reference: string;
  label: string;
  revision: number;
  lifecycle: "active" | "restricted" | "erased";
};
type Detail = Summary & {
  fields: Record<string, string>;
  consent: string;
  hold: boolean;
  requested: boolean;
  enquiries: number;
  receipts: { recorded_at: string; decision: string }[] | null;
};
type Opportunity = {
  revision: number;
  stage: string;
  deal: string | null;
  amount: number | null;
  assigned: string;
  history: { at: string; action: string }[];
};
const money = (v: string | number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(Number(v) / 100);
const date = (v: string, zone: string) =>
  new Date(v).toLocaleString(undefined, { timeZone: zone, timeZoneName: "short" });

export function useRequest({ workspace, refresh }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const grace = workspace.service_phase === "grace";
  const contactBlocked = busy || !workspace.fresh;
  async function run(
    path: string,
    body: object,
    success: string,
    after?: (r: Response) => Promise<void> | void,
    method: "POST" | "DELETE" = "POST",
  ) {
    // Mirror the activation policy; the API still checks every mutation independently.
    const permittedInGrace = path === "contacts/edit" ||
      (path === "contacts/privacy" && "action" in body &&
        (body.action === "withdraw" || body.action === "restrict"));
    if (contactBlocked || (grace && !permittedInGrace)) return;
    setBusy(true);
    setMessage("");
    try {
      const response = await sendJson(method, path, body, workspace.view_id);
      await after?.(response);
      setMessage(success);
    } catch (e) {
      const code = e instanceof Error ? e.message : "";
      setMessage(
        code === "409"
          ? "Record changed or action unavailable. Check the plan, consent and current version."
          : code === "422"
            ? "Check the fields and identifiers."
            : code === "429"
              ? "Capacity reached. Review usage before retrying."
              : code === "403"
                ? "Verify your permissions and sign in again."
                : "Result not confirmed. Check current records before retrying.",
      );
    } finally {
      await refresh();
      setBusy(false);
    }
  }
  return {
    run,
    busy,
    blocked: contactBlocked || grace,
    contactBlocked,
    feedback: (
      <>
        {!workspace.fresh && <p>Verify again to make changes.</p>}
        {message && (
          <p className="notice" role="status">
            {message}
          </p>
        )}
      </>
    ),
  };
}
export function useRecord<T>(path: string, body: object, props: Props) {
  const [result, setResult] = useState<{ query: string; data: T } | null>(null);
  const [attempt, retry] = useState(0);
  const [failed, setFailed] = useState(false);
  const query = JSON.stringify(body);
  const recheck = useEffectEvent(() => void props.refresh());
  const { view_id, as_of } = props.workspace;
  useEffect(() => {
    let current = true;
    setFailed(false);
    setResult((prev) => prev?.query === query ? prev : null);
    post(path, JSON.parse(query), view_id)
      .then((r) => r.json())
      .then((r) => {
        if (current) setResult({ query, data: r });
      })
      .catch((err) => {
        if (!current) return;
        setResult(null);
        setFailed(true);
        if (err.message === "401") recheck();
      });
    return () => {
      current = false;
    };
  }, [path, query, view_id, as_of, attempt]);
  return {
    // A slow search must not leave the previous page actionable under a new query.
    data: result?.query === query ? result.data : null,
    loading: failed ? (
      <div role="alert">
        <p>Record unavailable. Refresh or check access.</p>
        <button className="secondary" onClick={() => retry(attempt + 1)}>Retry loading</button>
      </div>
    ) : (
      <p role="status">Loading…</p>
    ),
  };
}

function StageHistory({ history, zone }: { history: Opportunity["history"]; zone: string }) {
  return (
    <>
      <h3>Stage history</h3>
      <ol>
        {history.map((entry) => (
          <li key={entry.action}>
            <strong>{entry.action.replace(".", " · ")}</strong>
            <small>{date(entry.at, zone)}</small>
          </li>
        ))}
      </ol>
    </>
  );
}

export function EnquiryHistory(props: Props & { id: string }) {
  const { data, loading } = useRecord<Opportunity>("deals/detail", { id: props.id }, props);
  return data ? <StageHistory history={data.history} zone={props.workspace.zone} /> : loading;
}

export function DealPanel(props: Props & { id: string; label: string; close: () => void }) {
  const { data: d, loading } = useRecord<Opportunity>("deals/detail", { id: props.id }, props);
  const { run, blocked, feedback } = useRequest(props);
  const [amount, setAmount] = useState(""),
    [agent, setAgent] = useState(""),
    [review, setReview] = useState<{ action: string; revision: number } | null>(null);
  const role = props.workspace.capability;
  function change(action: string) {
    if (d && !blocked) setReview({ action, revision: d.revision });
  }
  return (
    <section className="product deal card">
      <div className="line">
        <h2>{d ? props.label : "Deal details"}</h2>
        <button autoFocus className="icon" aria-label="Close deal details" onClick={props.close}>
          <X />
        </button>
      </div>
      {feedback}
      {!d ? (
        loading
      ) : (
        <>
          <p>Enquiry · {d.stage}</p>
          {d.deal && (
            <div className="decision">
              <strong>
                {money(d.amount!)} · {d.deal}
              </strong>
              <p>Estimated deal value, not a payment.</p>
            </div>
          )}
          <StageHistory history={d.history} zone={props.workspace.zone} />
          {review ? (
            <div className="decision">
              <h3>Confirm {review.action}?</h3>
              <p>
                {review.action === "assign"
                  ? `Sales agent: ${agent}`
                  : review.action === "open"
                    ? money(amount)
                    : "This stage change cannot be undone."}
              </p>
              <div className="line">
                <button className="secondary" autoFocus onClick={() => setReview(null)}>
                  Back
                </button>
                <button
                  className="primary"
                  disabled={blocked}
                  onClick={() => {
                    void run(
                      "deals/change",
                      {
                        ...review,
                        id: props.id,
                        ...(review.action === "assign"
                          ? { agent }
                          : review.action === "open"
                            ? { amount_minor: Number(amount) }
                            : {}),
                      },
                      "Deal updated.",
                    );
                    setReview(null);
                  }}
                >
                  Confirm change
                </button>
              </div>
            </div>
          ) : (
            <>
              {role !== "supervisor" &&
                d.stage === "qualified" &&
                (!d.deal ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      change("open");
                    }}
                  >
                    <label>
                      Deal value (INR paise)
                      <input
                        required
                        type="number"
                        min={1}
                        max={100000000000}
                        step={1}
                        disabled={blocked}
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                      />
                    </label>
                    <button disabled={blocked} className="primary">
                      Open deal
                    </button>
                  </form>
                ) : (
                  ["open", "proposal"].includes(d.deal) && (
                    <div className="line">
                      <button
                        className="primary"
                        disabled={blocked}
                        onClick={() => change(d.deal === "open" ? "proposal" : "won")}
                      >
                        {d.deal === "open" ? "Move to proposal" : "Mark won"}
                      </button>
                      <button className="secondary" disabled={blocked} onClick={() => change("lost")}>
                        Mark lost
                      </button>
                    </div>
                  )
                ))}
              {d.stage === "new" && <p>Qualify the enquiry before opening a deal.</p>}
              {role !== "sales_agent" && (!props.workspace.desk || props.workspace.desk.rights.includes("assign")) && d.stage !== "closed" && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    change("assign");
                  }}
                >
                  <h3>Reassign enquiry</h3>
                  <label>
                    New sales agent ID
                    <input
                      required
                      list="eligible-sales"
                      disabled={blocked}
                      value={agent}
                      onChange={(e) => setAgent(e.target.value.trim())}
                    />
                  </label>
                  <button className="secondary" disabled={blocked}>
                    Review assignment
                  </button>
                </form>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}

function EditContact({ record, props }: { record: Detail; props: Props }) {
  const [name, setName] = useState(record.label);
  const [fields, setFields] = useState(Object.entries(record.fields));
  const [evidence, setEvidence] = useState("");
  const [review, setReview] = useState("");
  const { run, busy, blocked, contactBlocked, feedback } = useRequest(props);
  const identity = { reference: record.reference, revision: record.revision };
  const editing = !!review || !!evidence || name !== record.label ||
    JSON.stringify(fields) !== JSON.stringify(Object.entries(record.fields));
  const valid = new Set(fields.map(([k]) => k.toLowerCase())).size === fields.length;
  return (
    <>
      {feedback}
      <div className="line">
        <h2>{record.label}</h2>
        <span className="count">{record.reference}</span>
      </div>
      <p>
        {record.enquiries} enquiries · {record.lifecycle} · Version {record.revision}
      </p>
      {record.lifecycle === "active" && props.onHistory && (
        <div className="contact-actions">
          <button className="secondary" disabled={blocked || editing}
            onClick={() => props.onHistory?.(record.reference, record.label)}>
            <Plus /> Add enquiry
          </button>
          {record.enquiries > 0 && (
            <button className="link" disabled={editing || busy}
              onClick={() => props.onHistory?.(record.reference)}>
              View enquiry history <ArrowRight />
            </button>
          )}
          {editing && <small>Save or undo your edits before leaving this contact.</small>}
        </div>
      )}
      {record.lifecycle === "active" && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void run(
              "contacts/edit",
              { ...identity, label: name, fields: Object.fromEntries(fields) },
              "Contact saved.",
            );
          }}
        >
          <fieldset disabled={contactBlocked || !!review}>
            <label>
              Display name
              <input required value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
            </label>
            {name.trim() !== record.label && record.consent === "granted" && (
              <p role="status">Changing the name withdraws the previous sharing consent.</p>
            )}
            <h3>Custom fields</h3>
            {Object.entries(props.workspace.desk?.fields ?? {}).map(([key, kind]) => (
              <button type="button" className="link" key={key} disabled={fields.length >= 5 || fields.some(([k]) => k.toLowerCase() === key.toLowerCase())}
                onClick={() => setFields([...fields, [key, ""]])}>+ {key} ({kind})</button>
            ))}
            {fields.map(([k, v], i) => (
              <div className="pair" key={i}>
                <input
                  required
                  aria-label={`Field ${i + 1} name`}
                  pattern="[A-Za-z][A-Za-z0-9_]{0,23}"
                  placeholder="Field_name"
                  value={k}
                  onChange={(e) => setFields(fields.map((a, n) => (n === i ? [e.target.value, v] : a)))}
                />
                <input
                  required
                  aria-label={`Field ${i + 1} value`}
                  maxLength={100}
                  type={props.workspace.desk?.fields[k] === "date" ? "date" : "text"}
                  placeholder={props.workspace.desk?.fields[k] === "number" ? "Amount (e.g. 12.50)" : "Value"}
                  value={v}
                  onChange={(e) => setFields(fields.map((a, n) => (n === i ? [k, e.target.value] : a)))}
                />
                <button
                  className="icon"
                  type="button"
                  aria-label={`Remove field ${i + 1}`}
                  onClick={() => setFields(fields.filter((_, n) => n !== i))}
                >
                  <X />
                </button>
              </div>
            ))}
            {!valid && <p role="alert">Field names must be unique.</p>}
            <button
              type="button"
              className="link"
              disabled={fields.length >= 5}
              onClick={() => setFields([...fields, ["", ""]])}
            >
              <Plus />
              Add field
            </button>
            <button disabled={!valid || !name.trim()} className="primary">
              Save contact
            </button>
          </fieldset>
        </form>
      )}
      <h3>
        <ShieldCheck />
        Privacy · {record.consent}
      </h3>
      <p>Consent applies to local contact sharing only. It never authorizes messaging.</p>
      {record.lifecycle === "active" && !review && (
        <>
          <label>
            Evidence ID for consent
            <input
              disabled={blocked}
              value={evidence}
              placeholder="Evidence UUID"
              onChange={(e) => setEvidence(e.target.value.trim())}
            />
          </label>
          <div className="line">
            <button className="secondary" disabled={blocked || !evidence} onClick={() => setReview("grant")}>
              Record consent
            </button>
            <button className="secondary" disabled={contactBlocked} onClick={() => setReview("withdraw")}>
              Withdraw
            </button>
          </div>
          <button className="link" disabled={contactBlocked} onClick={() => setReview("restrict")}>
            Restrict contact
          </button>
        </>
      )}
      {record.lifecycle === "restricted" &&
        !review &&
        (record.hold ? (
          <p>Retention hold in effect.</p>
        ) : props.workspace.capability !== "workspace_owner" ? (
          <p>Only a workspace owner can permanently redact this restricted contact.</p>
        ) : (
          <button disabled={blocked} className="secondary" onClick={() => setReview("erase")}>
            Review redaction
          </button>
        ))}
      {review && (
        <div className="decision">
          <strong>Confirm {review}?</strong>
          <p>
            {review === "erase"
              ? "Permanently redact the name, custom fields and enquiry interests. Codes, receipts and financial history remain."
              : review === "restrict"
                ? "Withdraw consent and remove this record from the active pipeline."
                : "Record this decision. This replaces any unsaved edits."}
          </p>
          <div className="line">
            <button className="secondary" autoFocus onClick={() => setReview("")}>
              Back
            </button>
            <button
              className="primary"
              disabled={review === "withdraw" || review === "restrict" ? contactBlocked : blocked}
              onClick={() => {
                void run(
                  "contacts/privacy",
                  { ...identity, action: review, ...(review === "grant" ? { evidence } : {}) },
                  "Decision recorded.",
                );
                setReview("");
              }}
            >
              Confirm decision
            </button>
          </div>
        </div>
      )}
      {record.receipts?.map((r) => (
        <p key={r.recorded_at}>
          {r.decision} · {date(r.recorded_at, props.workspace.zone)}
        </p>
      ))}
    </>
  );
}
function ContactDetail(props: Props & { reference: string; close: () => void }) {
  const { data, loading } = useRecord<Detail>("contacts/detail", { reference: props.reference }, props);
  return (
    <section className="card">
      <button className="link" autoFocus onClick={props.close}>
        <ChevronLeft />
        All contacts
      </button>
      {data ? <EditContact key={data.revision} record={data} props={props} /> : loading}
    </section>
  );
}
export function Contacts(props: Props & {
  position: DirectoryPosition | undefined;
  openPipeline: (position: DirectoryPosition, name?: string) => void;
}) {
  const selected = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [term, setTerm] = useState(props.position?.term ?? ""),
    [draft, setDraft] = useState(term),
    [history, setHistory] = useState<string[]>(props.position?.history ?? []),
    [reference, setReference] = useState(props.position?.reference ?? "");
  const { data, loading } = useRecord<{ entries: Summary[]; next: string | null }>(
    "contacts/page",
    { term, after: history.at(-1) },
    props,
  );
  return (
    <div className="pipeline access product">
      <section className="card">
        <h2>Contact directory</h2>
        <p>Use opaque contact codes. Synthetic data only.</p>
        <form
          className="lookup"
          onSubmit={(e) => {
            e.preventDefault();
            setHistory([]);
            setTerm(draft.trim());
          }}
        >
          <input
            type="search"
            ref={search}
            aria-label="Search contacts"
            placeholder="Name or code"
            maxLength={80}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <button className="secondary" aria-label="Find contacts">
            <Search />
          </button>
        </form>
        {term && (
          <div className="line">
            <small>Results for “{term}”</small>
            <button className="link" onClick={() => {
              setHistory([]);
              setTerm("");
              setDraft("");
              search.current?.focus();
            }}>Clear search</button>
          </div>
        )}
        {!data ? (
          loading
        ) : (
          <>
            <p role="status">{data.entries.length
              ? `Page ${history.length + 1} · ${data.entries.length} shown`
              : term ? "No matching contacts. Try another name or code." : "No contacts found."}</p>
            {data.entries.map((row) => (
              <button
                className="result"
                key={row.reference}
                ref={row.reference === reference ? selected : undefined}
                aria-pressed={row.reference === reference}
                onClick={() => setReference(row.reference)}
              >
                <span>
                  <strong>{row.label}</strong>
                  <small>
                    {row.reference} · {row.lifecycle}
                  </small>
                </span>
                <ArrowRight />
              </button>
            ))}
            <div className="line">
              {history.length > 0 && (
                <button className="secondary" onClick={() => setHistory(history.slice(0, -1))}>
                  Previous
                </button>
              )}
              {data.next && (
                <button className="secondary" onClick={() => setHistory([...history, data.next!])}>
                  Next
                </button>
              )}
            </div>
          </>
        )}
      </section>
      {reference ? (
        <ContactDetail
          {...props}
          key={reference}
          reference={reference}
          onHistory={(code, name) => props.openPipeline({ term, history, reference: code }, name)}
          close={() => {
            (selected.current ?? search.current)?.focus();
            setReference("");
          }}
        />
      ) : (
        <section className="card">
          <h2>Contact details</h2>
          <p>
            Select a contact to see its enquiry count, edit fields or manage consent. Add new contacts through
            Enquiries.
          </p>
          {props.workspace.capability === "workspace_owner" && (
            <p>For CSV or JSON files, go to Workspace controls → Contact transfers.</p>
          )}
        </section>
      )}
    </div>
  );
}
type TransferRow = { reference: string; label: string };
// Single-line fields only: contact labels cannot contain control characters.
function csvRows(text: string): TransferRow[] {
  const lines = text.replace(/\r?\n$/, "").split(/\r?\n/);
  function fields(line: string) {
    const pair = /^("(?:[^"]|"")*"|[^,"]*),("(?:[^"]|"")*"|[^,"]*)$/.exec(line);
    if (!pair) throw Error();
    return pair.slice(1).map((v) => (v.startsWith('"') ? v.slice(1, -1).replaceAll('""', '"') : v));
  }
  const [code, name] = fields(lines.shift() ?? "");
  if (code !== "reference" || name !== "label") throw Error();
  return lines.map((line) => {
    const [reference, label] = fields(line);
    if (!reference || !label) throw Error();
    return { reference, label };
  });
}
function contactCSV(rows: TransferRow[]) {
  function cell(value: string) {
    // Quoting alone does not prevent a spreadsheet evaluating a formula.
    const safe = /^[\s\p{C}]*[=+@\-＝＋＠－]/u.test(value) ? "'" + value : value;
    return `"${safe.replaceAll('"', '""')}"`;
  }
  return new Blob(
    ["\uFEFFreference,label\r\n", ...rows.map((r) => `${cell(r.reference)},${cell(r.label)}\r\n`)],
    { type: "text/csv;charset=utf-8" },
  );
}

function Transfers({ props, controls }: { props: Props; controls: Control }) {
  const owner = props.workspace.capability === "workspace_owner";
  const { run, blocked, feedback } = useRequest(props);
  const [refs, setRefs] = useState("");
  const [problem, setProblem] = useState("");
  const [rows, setRows] = useState<TransferRow[]>([]);
  const readId = useRef(0);
  const panel = useRef<HTMLElement>(null);
  async function parse(file: File | undefined) {
    const id = ++readId.current;
    setRows([]);
    setProblem("");
    if (!file) return;
    try {
      if (file.size > 3500) throw Error();
      const text = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
      const parsed = /\.csv$/i.test(file.name) ? csvRows(text) : JSON.parse(text);
      if (!Array.isArray(parsed) || !parsed.length || parsed.length > 10) throw Error();
      const rows = parsed.map((row) => {
        if (
          typeof row?.reference !== "string" ||
          typeof row.label !== "string" ||
          Object.keys(row).length !== 2
        )
          throw Error();
        const reference = row.reference.trim(),
          label = row.label.trim();
        if (
          !/^[A-Z0-9][A-Z0-9_-]{0,31}$/.test(reference) ||
          !label ||
          [...label].length > 80 ||
          /\p{C}/u.test(label)
        )
          throw Error();
        return { reference, label };
      });
      if (
        new Set(rows.map((r) => r.reference)).size !== rows.length ||
        new TextEncoder().encode(JSON.stringify({ rows })).length > 4096
      )
        throw Error();
      if (id === readId.current) setRows(rows);
    } catch {
      if (id === readId.current)
        setProblem(
          "Use UTF-8 CSV with header reference,label or a JSON array. Include 1–10 unique uppercase codes and names. Maximum 3,500 bytes.",
        );
    }
  }
  async function download(response: Response, format: "csv" | "json") {
    const file = format === "csv" ? contactCSV(await response.json()) : await response.blob();
    // A one-shot collection may already be committed. Never dispatch it after
    // navigating away, losing verification, hiding the tab or going offline.
    if (!panel.current?.isConnected || document.hidden || !navigator.onLine) {
      throw Error("Collection interrupted");
    }
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = `contacts.${format}`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <section className="card" ref={panel}>
      <h2>Contact transfers</h2>
      {feedback}
      {controls.plan !== "team" ? (
        <p>Transfers require the Team plan. No automatic upgrades.</p>
      ) : (
        <>
          {owner && (
            <>
              <h3>Import CSV or JSON</h3>
              <p>
                Up to 10 new synthetic contacts. CSV header: <code>reference,label</code>. Existing codes
                cancel the entire import. Import does not grant consent.
              </p>
              <label>
                Contact file
                <input
                  type="file"
                  accept=".csv,.json"
                  disabled={blocked}
                  onChange={(e) => {
                    void parse(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
              </label>
              {problem && <p role="alert">{problem}</p>}
              {rows.map((r, i) => (
                <p key={i}>
                  {r.reference} · {r.label}
                </p>
              ))}
              {!!rows.length && (
                <button
                  className="secondary"
                  disabled={blocked}
                  onClick={() =>
                    void run("contacts/import", { rows }, "Contacts imported.", () => setRows([]))
                  }
                >
                  Confirm import
                </button>
              )}
              <h3>Export contacts</h3>
              <p>
                Choose 1–10 consenting contacts. Check the selection, then download once within 10 minutes. No
                other person needs to approve.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(
                    "contacts/export",
                    { references: refs.split(",").map((r) => r.trim().toUpperCase()) },
                    "Export ready. Check the contact codes before downloading.",
                    () => {
                      setRefs("");
                    },
                  );
                }}
              >
                <label>
                  Contact codes
                  <input
                    required
                    disabled={blocked}
                    value={refs}
                    onChange={(e) => setRefs(e.target.value)}
                    placeholder="Separate codes with commas"
                  />
                </label>
                <button className="secondary" disabled={blocked || !refs.trim()}>
                  Prepare export
                </button>
              </form>
            </>
          )}
          {owner ? (
            <>
              {" "}
              <h3>Your exports</h3>
              {!controls.requests?.length && <p>No exports ready.</p>}
              {controls.requests?.map((x) => (
                <div key={x.id} className="decision">
                  <strong>Ready to download</strong>
                  <p>
                    {Object.entries(x.records)
                      .map(([k, v]) => `${k} v${v}`)
                      .join(", ")}
                  </p>
                  <small>Expires {date(x.expires, props.workspace.zone)}</small>
                  <div className="line">
                    {(["csv", "json"] as const).map((format) => (
                      <button
                        key={format}
                        className="primary"
                        disabled={blocked}
                        onClick={() =>
                          void run(
                            "contacts/decision",
                            { ticket: x.id, action: "collect" },
                            "One-time export consumed.",
                            (r) => download(r, format),
                          )
                        }
                      >
                        Download {format.toUpperCase()}
                      </button>
                    ))}
                    <button
                      className="link"
                      disabled={blocked}
                      onClick={() =>
                        void run("contacts/decision", { ticket: x.id, action: "cancel" }, "Export cancelled.")
                      }
                    >
                      Cancel export
                    </button>
                  </div>
                </div>
              ))}
            </>
          ) : (
            <p>Only the workspace owner can import or export contacts.</p>
          )}
        </>
      )}
    </section>
  );
}
export function Controls(props: Props) {
  const c = props.workspace.controls;
  const { run, blocked, feedback } = useRequest(props);
  const [viewer, setViewer] = useState(""),
    [agent, setAgent] = useState(""),
    [review, setReview] = useState(false);
  if (!c) return null;
  return (
    <div className="pipeline access product">
      <section className="card">
        <div className="line">
          <h2>Workspace plan</h2>
          <span className="count">{c.plan}</span>
        </div>
        <p>
          {c.used} of {c.limit} contact slots used, including restricted records
        </p>
        <progress value={c.used} max={c.limit} aria-label="Contact usage" />
        {props.workspace.capability === "workspace_owner" && (
          <>
            <h3>Internal wallet</h3>
            {c.wallet ? (
              <>
                <p>{c.wallet.currency} · Minor units · No live payments</p>
                <div className="totals">
                  <div>
                    Available<b>{c.wallet.available}</b>
                  </div>
                  <div>
                    Held<b>{c.wallet.held}</b>
                  </div>
                </div>
                <p>
                  Settled {c.wallet.settled} · Cap {c.wallet.cap}
                </p>
                {c.wallet.entries?.map((r, i) => (
                  <div className="entry" key={i}>
                    <strong>
                      {r.kind} · {r.amount}
                    </strong>
                    <small>{date(r.happened_at, props.workspace.zone)}</small>
                  </div>
                ))}
              </>
            ) : (
              <p>
                {props.workspace.fresh
                  ? "No budget configured. Spending is disabled."
                  : "Verify again to view balances."}
              </p>
            )}
          </>
        )}
        {props.workspace.capability === "workspace_owner" && (
          <>
            {" "}
            <h3>Team visibility</h3>
            <p>
              Link a supervisor or masked reader to an active sales agent. Use member IDs from Team &
              invitations.
            </p>
            {feedback}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!review) setReview(true);
                else
                  void run("team/scope", { viewer, agent, enabled: true }, "Team scope saved.", () => {
                    setViewer("");
                    setAgent("");
                    setReview(false);
                  });
              }}
            >
              <label>
                Viewer ID
                <input
                  required
                  disabled={blocked || review}
                  value={viewer}
                  onChange={(e) => setViewer(e.target.value.trim())}
                />
              </label>
              <label>
                Sales agent ID
                <input
                  required
                  disabled={blocked || review}
                  value={agent}
                  onChange={(e) => setAgent(e.target.value.trim())}
                />
              </label>
              {review && (
                <button type="button" className="link" onClick={() => setReview(false)}>
                  Edit IDs
                </button>
              )}
              <button className="secondary" disabled={blocked}>
                {review ? "Confirm visibility" : "Review visibility"}
              </button>
            </form>
            {c.links?.map((l) => (
              <div className="entry" key={l.viewer + l.agent}>
                <span>
                  {l.active ? "Active" : "Expired"} · {l.viewer}
                  <small>Agent · {l.agent}</small>
                </span>
                <button
                  disabled={blocked}
                  onClick={() =>
                    void run(
                      "team/scope",
                      { viewer: l.viewer, agent: l.agent, enabled: false },
                      "Visibility removed.",
                    )
                  }
                >
                  Remove link
                </button>
              </div>
            ))}
          </>
        )}
      </section>
      <Transfers key={`${c.plan}:${props.workspace.fresh}`} controls={c} props={props} />
    </div>
  );
}
