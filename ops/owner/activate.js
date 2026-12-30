const title = document.querySelector("#title"),
  message = document.querySelector("#message"),
  content = document.querySelector("#content"),
  actions = document.querySelector("#actions");
let epoch = 0, pendingRequest, expiry;
function clearStep() {
  epoch++;
  pendingRequest?.abort();
  clearTimeout(expiry);
}
function show(step, heading, text) {
  document.querySelectorAll("li").forEach((li, i) => {
    if (i === step) li.setAttribute("aria-current", "step");
    else li.removeAttribute("aria-current");
  });
  title.textContent = heading;
  message.textContent = text;
  content.replaceChildren();
  actions.replaceChildren();
  title.focus();
}
function add(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function button(text, run) {
  add(actions, "button", text).onclick = run;
}
function choose(label, options) {
  const input = add(add(content, "label", label), "select", "");
  for (const value of options) add(input, "option", value);
  return input;
}
function start() {
  clearStep();
  document.querySelector("h1").textContent = "Welcome to OmniFlow";
  document.querySelector('li[value="3"]').textContent = "Activate workspace";
  document.querySelector('li[value="2"]').textContent = "Review your plan";
  show(
    0,
    "Verify your identity",
    "Returning member? Verify with your business identity to choose a workspace. New here? Use your owner or team invitation.",
  );
  if (!navigator.onLine || document.hidden) return lock();
  button("Sign in to a workspace", () => request({ op: "workspaces" }));
  button("Back to CRM", () => location.replace("/"));
  button("Set up a business account", () => {
    document.querySelector("h1").textContent = "Set up your workspace";
    show(0, "Register with an owner invitation", "Your verified identity must match the designated owner. Review the plan before accepting. Register a passkey under Security & access after signing in.");
    button("Verify and continue", () => request({ op: "review" }));
    button("Back", start);
  });
  button("Review team invitation", () => request({ op: "team" }));
  button("Recover a lost device", () => {
    show(
      0,
      "Recover a lost device",
      "Use a separate enrolled factor. Recovery revokes your sessions and passkeys across all businesses and cancels pending invitations. It does not transfer ownership.",
    );
    button("I have another factor", () => {
      show(0, "Revoke all devices?", "Verify with the independent factor to continue. This signs you out everywhere and cannot be undone.");
      button("Verify and revoke devices", () => request({ op: "recover" }));
      button("Cancel", start);
    });
    button("I lost all factors", () => {
      show(0, "Access stays locked", "Recovery requires independent proof from your identity provider. Support cannot unlock your account by email, payment or a code sent in chat.");
      button("Return to sign in", start);
    });
    button("Cancel", start);
  });
}
async function request(action) {
  if (document.hidden || !navigator.onLine) return start();
  clearStep();
  const current = epoch;
  pendingRequest = new AbortController();
  for (const el of document.querySelectorAll("button,select"))
    el.disabled = true;
  message.textContent = "Checking your account…";
  try {
    const login = action.op === "session" || action.op === "join";
    const res = await fetch(
      action.op === "join"
        ? "/api/invitations/accept"
        : login
          ? "/api/session"
          : "/api/activation",
      {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.any([pendingRequest.signal, AbortSignal.timeout(12000)]),
        headers: { "Content-Type": "application/json", "X-Omni-Request": "1" },
        body: JSON.stringify(action.op === "session" ? { choice: action.choice } : action),
      },
    );
    if (current !== epoch) return;
    if (!res.ok) throw new Error(String(res.status));
    if (login) {
      if (res.status !== 204) throw new Error("unexpected");
      location.replace("/");
      return;
    }
    const data = await res.json();
    if (current !== epoch) return;
    if (data.state === "workspaces") {
      document.querySelector("h1").textContent = "Your workspaces";
      document.querySelector('li[value="2"]').textContent = "Choose a workspace";
      document.querySelector('li[value="3"]').textContent = "Sign in";
      show(1, "Choose a workspace", data.choices.length
        ? "Select a business to verify your access again."
        : "No available workspaces. If you have an invitation, return to sign in to review it.");
      for (const item of data.choices) {
        button(`${item.business} · ${item.role.replaceAll("_", " ")}`, () =>
          request({ op: "session", choice: item.choice }));
      }
      button("Return to sign in", start);
      return;
    }
    if (action.op === "reissue") {
      start();
      return;
    }
    if (data.state === "invited") {
      document.querySelector("h1").textContent = "Join your team";
      document.querySelector('li[value="2"]').textContent = "Review invitation";
      show(
        1,
        data.business,
        `Join as ${data.role.replaceAll("_", " ")}. This invitation expires ${new Date(data.expires).toUTCString()}.`,
      );
      button("Accept and open workspace", () =>
        request({ op: "join", invitation: data.invitation }),
      );
      button("Exit without accepting", start);
      return;
    }
    if (data.state === "revoked") {
      show(
        0,
        "Devices revoked",
        "Enroll again with the trusted identity provider before signing in.",
      );
      button("Return to sign in", start);
      return;
    }
    if (!["pending", "applying", "active"].includes(data.state)) throw new Error("unexpected");
    const pending = data.state === "pending",
      applying = data.state === "applying";
    show(
      pending ? 1 : 2,
      data.business,
      pending
        ? "Review your subscription and choose your workspace preferences."
        : applying
          ? "Claim saved. Finish activation to create your workspace."
          : data.amend
            ? "Choose a member to remove before entering this smaller plan."
            : "Workspace activated. Sign in again to open your CRM. Then add a passkey under Security & access.",
    );
    const rows = add(content, "dl", "");
    for (const [key, value] of Object.entries({
      Plan: data.tier === "team" ? "Team" : "Starter",
      Billing: data.cadence,
      Status: data.phase,
      Seats: data.seats,
      "Contact limit": data.contacts,
      "Term ends (UTC)": data.deadline.slice(0, 10),
    })) {
      add(rows, "dt", key);
      add(rows, "dd", value);
    }
    const generation = data.generation;
    if (pending) {
      add(
        content,
        "small",
        `Invitation expires ${new Date(data.expires).toUTCString()}`,
      );
      const zone = choose("Time zone", [
          "Asia/Kolkata",
          "UTC",
          "Europe/London",
          "America/New_York",
        ]),
        accent = choose("Brand color", ["iris", "ocean", "grove", "slate"]);
      button("Accept owner invitation", () =>
        request({
          op: "claim",
          operation: crypto.randomUUID(),
          generation,
          zone: zone.value,
          accent: accent.value,
        }),
      );
    } else if (applying) {
      button("Activate workspace", () =>
        request({ op: "apply", generation, operation: data.operation }),
      );
    } else if (data.amend) {
      for (const member of data.amend)
        button(`Remove ${member.role} · ${member.id}`, () => {
          show(
            2,
            "Remove this member?",
            `${member.role} · ${member.id} will lose access to ${data.business}.`,
          );
          button("Confirm removal", () =>
            request({ op: "remove", generation, operation: member.id }),
          );
          button("Cancel", start);
        });
    } else button("Sign in to CRM", () => request({ op: "session" }));
    button("Exit setup", start);
  } catch (err) {
    if (current !== epoch) return;
    const owner = ["review", "claim", "apply", "remove", "reissue"].includes(action.op);
    const text = err.message === "429" ? "Too many attempts. Wait a minute before verifying again."
      : err.message === "401" ? "A fresh verified identity is required."
      : action.op === "recover" ? "Device revocation was not confirmed. Verify your identity independently before trying again."
      : "Verify again to check the latest status. Do not repeat an action until you know its outcome.";
    show(0, "Access not confirmed", text);
    if (owner) {
      button("Check status", () => request({ op: "review" }));
      button("Replace expired invitation", () => request({ op: "reissue" }));
    }
    button("Return to sign in", start);
  } finally {
    if (current === epoch) expiry = setTimeout(start, 120000);
  }
}
window.addEventListener("pagehide", start);
window.addEventListener("pageshow", event => { if (event.persisted) start(); });
function lock() {
  clearStep();
  show(0, "Access locked", "Reconnect and verify again. No action will be repeated automatically.");
  button("Check connection", start);
}
window.addEventListener("offline", lock);
window.addEventListener("online", start);
document.addEventListener("visibilitychange", start);
start();
