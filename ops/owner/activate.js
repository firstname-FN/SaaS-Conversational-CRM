const title = document.querySelector("#title"),
  message = document.querySelector("#message"),
  content = document.querySelector("#content"),
  actions = document.querySelector("#actions");
let epoch = 0;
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
  epoch++;
  document.querySelector("h1").textContent = "Set up your workspace";
  document.querySelector('li[value="2"]').textContent = "Review your plan";
  show(
    0,
    "Verify your identity",
    "Use your verified business account and a passkey or authenticator app to review your invitation.",
  );
  button("Verify and continue", () => request({ op: "review" }));
  button("Review team invitation", () => request({ op: "team" }));
  button("Recover a lost device", () => {
    show(
      0,
      "Revoke all devices?",
      "Independent verification is required. All your sessions and passkeys across businesses will be revoked.",
    );
    button("Verify and revoke devices", () => request({ op: "recover" }));
    button("Cancel", start);
  });
}
async function request(action) {
  const current = ++epoch;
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
        headers: { "Content-Type": "application/json", "X-Omni-Request": "1" },
        body: JSON.stringify(action.op === "session" ? {} : action),
      },
    );
    if (current !== epoch) return;
    if (!res.ok) throw new Error(String(res.status));
    if (login) {
      location.replace("/");
      return;
    }
    const data = await res.json();
    if (current !== epoch) return;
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
            : "Workspace activated. Sign in again to open your CRM.",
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
    show(
      0,
      "Access not confirmed",
      err.message === "401"
        ? "A fresh verified identity is required."
        : "Review the latest status before continuing. If the invitation expired, request a replacement.",
    );
    button("Check status", () => request({ op: "review" }));
    button("Replace expired invitation", () => request({ op: "reissue" }));
    button("Return to sign in", start);
  }
}
window.addEventListener("pagehide", start);
window.addEventListener("offline", start);
start();
