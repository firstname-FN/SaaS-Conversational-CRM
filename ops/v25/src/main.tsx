import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ChevronDown,
  Clock3,
  History,
  LockKeyhole,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import "./style.css";

type Phase = "draft" | "pending" | "active" | "denied" | "expired" | "ended" | "revoked";
type Command = "state" | "request" | "approve" | "deny" | "read" | "end";
type CaseState = {
  code: string;
  workspace: string;
  actor: string;
  requester: string;
  view: string;
  revision: number;
  phase: Phase;
  deadline: string;
  now: string;
  sessionEnd: string;
  fresh: boolean;
  canVote: boolean;
  canRead: boolean;
  votes: number;
  metrics: null | { waiting: number; leased: number; dead: number; oldest: number };
  history: { seq: number; recorded: string; badge: string | null; event: string }[];
};
const titles: Record<Phase, string> = {
  draft: "Request temporary support",
  pending: "Awaiting approval",
  active: "Temporary support active",
  denied: "Request denied",
  expired: "Time limit reached",
  ended: "Case closed",
  revoked: "Access revoked",
};
const events: Record<string, string> = {
  requested: "Review requested",
  approved: "First approval",
  activated: "Second approval · access started",
  denied: "Request denied",
  ended: "Case closed",
  expired: "Time limit reached",
  revoked: "Access revoked",
  read: "Queue snapshot viewed",
  refused: "Action refused",
};
const time = (value: string) => new Date(value).toISOString().slice(11, 19) + " UTC";
const live = (phase: Phase) => ["draft", "pending", "active"].includes(phase);

function App() {
  const [item, setItem] = useState<CaseState | null>(null);
  const [notice, setNotice] = useState("Checking operator access…");
  const [busy, setBusy] = useState(false);
  const [remaining, setRemaining] = useState(0);
  const [confirm, setConfirm] = useState<"approve" | "deny" | null>(null);
  const current = useRef<CaseState | null>(null);
  const generation = useRef(0);
  const inFlight = useRef<AbortController | null>(null);
  const until = useRef(0);
  const sampleUntil = useRef(0);
  const sessionUntil = useRef(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const review = useRef<HTMLButtonElement>(null);

  const lock = useCallback((message: string) => {
    generation.current++;
    inFlight.current?.abort();
    inFlight.current = null;
    current.current = null;
    setItem(null);
    setConfirm(null);
    setBusy(false);
    setNotice(message);
  }, []);

  const run = useCallback(
    async (command: Command = "state") => {
      if (document.hidden || !navigator.onLine) return lock("Reconnect and verify your session.");
      const previous = current.current;
      if (command !== "state" && !previous) return;
      const id = ++generation.current;
      inFlight.current?.abort();
      const controller = new AbortController();
      inFlight.current = controller;
      const start = performance.now();
      const timeout = window.setTimeout(() => controller.abort(), 4000);
      if (command !== "state") {
        setBusy(true);
        setConfirm(null);
        if (previous) setItem({ ...previous, metrics: null });
      }
      try {
        const res = await fetch("/api/case", {
          method: "POST",
          cache: "no-store",
          credentials: "same-origin",
          redirect: "error",
          signal: controller.signal,
          headers: { "Content-Type": "application/json", "X-Omni-Request": "1" },
          body: JSON.stringify(
            command === "state"
              ? { command }
              : { command, view: previous?.view, revision: previous?.revision },
          ),
        });
        if (id !== generation.current) return;
        if (!res.ok)
          return lock(
            res.status === 401
              ? "Verify your operator identity and case assignment to continue."
              : "Action not confirmed. Check the case before trying again.",
          );
        const data: CaseState = await res.json();
        if (id !== generation.current || document.hidden || !navigator.onLine) return;
        // Subtract the full round trip; never extend a grant using the browser wall clock.
        sessionUntil.current = start + Date.parse(data.sessionEnd) - Date.parse(data.now);
        if (!(sessionUntil.current > performance.now())) return lock("Verify your operator identity again.");
        until.current = start + Date.parse(data.deadline) - Date.parse(data.now);
        if (live(data.phase) && !(until.current > performance.now()))
          return lock("Time limit reached. Check the case status.");
        if (previous && previous.view !== data.view)
          return lock("Operator session changed. Check your assignment.");
        const changed = previous?.revision !== data.revision;
        if (changed) setConfirm(null);
        if (command === "read") sampleUntil.current = start + 10000;
        if (!changed && command === "state" && data.canRead && performance.now() < sampleUntil.current)
          data.metrics = previous?.metrics ?? null;
        if (!data.canRead) data.metrics = null;
        current.current = data;
        setItem(data);
        setRemaining(Math.max(0, Math.ceil((until.current - performance.now()) / 1000)));
        if (changed && previous) requestAnimationFrame(() => heading.current?.focus());
      } catch {
        if (id === generation.current) lock("Connection interrupted. Check the case before trying again.");
      } finally {
        clearTimeout(timeout);
        if (id === generation.current) {
          inFlight.current = null;
          setBusy(false);
        }
      }
    },
    [lock],
  );

  useEffect(() => {
    const clear = () => lock("Private view cleared. Verify the case to continue.");
    const visibility = () => {
      if (document.hidden) clear();
    };
    window.addEventListener("offline", clear);
    window.addEventListener("pagehide", clear);
    document.addEventListener("visibilitychange", visibility);
    void run();
    const poll = setInterval(() => {
      if (!inFlight.current && current.current && live(current.current.phase)) void run();
    }, 2000);
    const timer = setInterval(() => {
      const c = current.current;
      if (!c) return;
      if (performance.now() >= sessionUntil.current) return lock("Verify your operator identity again.");
      if (!live(c.phase)) return;
      const left = until.current - performance.now();
      if (left <= 0) {
        lock("Time limit reached. Checking case status…");
        void run();
      } else {
        setRemaining(Math.ceil(left / 1000));
        if (c.metrics && performance.now() >= sampleUntil.current) {
          current.current = { ...c, metrics: null };
          setItem(current.current);
        }
      }
    }, 200);
    return () => {
      clearInterval(poll);
      clearInterval(timer);
      window.removeEventListener("offline", clear);
      window.removeEventListener("pagehide", clear);
      document.removeEventListener("visibilitychange", visibility);
      generation.current++;
      inFlight.current?.abort();
    };
  }, [run, lock]);

  const owner = item?.actor === item?.requester;
  const active = item?.phase === "active";
  const pending = item?.phase === "pending";
  const draft = item?.phase === "draft";
  const countdown = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
  const title = item
    ? !owner && (pending || draft)
      ? "Review temporary support"
      : titles[item.phase]
    : "Operator verification";
  return (
    <>
      <header>
        <div className="mast">
          <svg className="mark" viewBox="0 0 36 36" aria-hidden="true">
            <rect width="36" height="36" rx="10" fill="#0666da" />
            <path
              d="M5 18Q11 5 18 16T31 15M5 24Q11 11 18 22T31 21"
              stroke="white"
              fill="none"
              strokeWidth="2.6"
              strokeLinecap="round"
            />
          </svg>
          <strong>OmniFlow</strong>
          <span className="slash">/</span>Operator console
          <small>
            <ShieldCheck size={17} />
            Local rehearsal
          </small>
        </div>
      </header>
      {active && item && (
        <aside aria-label="Active session">
          <div>
            <Clock3 />
            <strong>
              {item.workspace} · {item.requester}
            </strong>
            <span>
              Ends {time(item.deadline)} · <span role="timer">{countdown}</span>
            </span>
            <button onClick={() => run("end")}>
              <X /> End now
            </button>
          </div>
        </aside>
      )}
      <main>
        <section className="panel" aria-labelledby="title">
          <h1 ref={heading} tabIndex={-1} id="title">
            {title}
          </h1>
          {!item ? (
            <>
              <p role="status">{notice}</p>
              <button className="primary" onClick={() => run()}>
                <RefreshCw /> Check access
              </button>
            </>
          ) : (
            <>
              <ol>
                <li>
                  <div>
                    <h2>Case scope</h2>
                    <p>
                      {item.workspace} · Queue lag · {item.code}
                    </p>
                  </div>
                  <b className="amber">Restricted</b>
                </li>
                <li>
                  <div>
                    <h2>Resource</h2>
                    <p>Queue metadata only</p>
                  </div>
                  <b>Read only</b>
                </li>
                <li>
                  <div>
                    <h2>Session limit</h2>
                    <p>{active ? `Until ${time(item.deadline)}` : "15 minutes after approval"}</p>
                  </div>
                  <b className={active ? "green" : ""}>{active ? "Active" : "Not active"}</b>
                </li>
                <li>
                  <div>
                    <h2>Two reviewers</h2>
                    <p role="status">
                      {item.votes === 0 ? "No approvals received" : `${item.votes} of 2 approvals`}
                    </p>
                  </div>
                  <b className={item.canRead ? "green" : "red"}>
                    {item.canRead ? "Access granted" : "Access blocked"}
                  </b>
                </li>
              </ol>
              <p className="limit">
                <LockKeyhole />
                No conversation content, secrets or sending rights.
              </p>
              <p className="context">
                Signed in as {item.actor} · Requested by {item.requester}
              </p>
              {pending && <p>Review closes at {time(item.deadline)}. Both reviewers must approve.</p>}
              {draft && !owner && <p>Waiting for the assigned operator to submit this case.</p>}
              {active && !item.canRead && (
                <p>Only the original requester session can inspect queue counts.</p>
              )}
              {!item.fresh && (draft || pending) && (
                <p role="alert">Fresh verification required for requests and decisions.</p>
              )}
              {confirm && (
                <p role="alert">
                  {confirm === "approve" ? "Approve" : "Deny"} {item.requester}’s request for {item.workspace}
                  ?
                </p>
              )}
              <div className="actions">
                {draft && owner && (
                  <button className="primary" disabled={!item.fresh || busy} onClick={() => run("request")}>
                    Submit for review <ArrowRight />
                  </button>
                )}
                {pending && item.canVote && !confirm && (
                  <>
                    <button
                      className="primary"
                      disabled={!item.fresh || busy}
                      onClick={() => {
                        setConfirm("approve");
                        requestAnimationFrame(() => review.current?.focus());
                      }}
                    >
                      Approve request
                    </button>
                    <button
                      disabled={!item.fresh || busy}
                      onClick={() => {
                        setConfirm("deny");
                        requestAnimationFrame(() => review.current?.focus());
                      }}
                    >
                      Deny request
                    </button>
                  </>
                )}
                {confirm && item.canVote && (
                  <>
                    <button
                      ref={review}
                      className="primary"
                      disabled={!item.fresh || busy}
                      onClick={() => run(confirm)}
                    >
                      {confirm === "approve" ? "Confirm approval" : "Confirm denial"}
                    </button>
                    <button onClick={() => setConfirm(null)}>Back</button>
                  </>
                )}
                {((draft && owner) || (pending && !item.canVote)) && (
                  <button disabled={busy} onClick={() => run("end")}>
                    {owner ? "Cancel" : "Withdraw approval"}
                  </button>
                )}
                {item.canRead && (
                  <button className="primary" disabled={busy} onClick={() => run("read")}>
                    <RefreshCw /> View queue snapshot
                  </button>
                )}
              </div>
              {item.metrics && (
                <div className="snapshot" role="status">
                  <h2>Queue snapshot</h2>
                  <p>Read only · clears after 10 seconds</p>
                  <dl>
                    {Object.entries({
                      Waiting: item.metrics.waiting,
                      Leased: item.metrics.leased,
                      "Dead letters": item.metrics.dead,
                      "Oldest open": `${item.metrics.oldest}s`,
                    }).map(([name, value]) => (
                      <div key={name}>
                        <dt>{name}</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </>
          )}
        </section>
        {item && (
          <details>
            <summary>
              <History />
              Access history <ChevronDown />
            </summary>
            {item.history.length ? (
              <>
                <p>Last 20 case events · UTC</p>
                {item.history.map((h) => (
                  <div className="event" key={h.seq}>
                    <span>
                      {events[h.event]} · {h.badge ?? "System"}
                    </span>
                    <time dateTime={h.recorded}>{time(h.recorded)}</time>
                  </div>
                ))}
              </>
            ) : (
              <p>No actions recorded yet.</p>
            )}
          </details>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
