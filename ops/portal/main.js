import { reporting } from './reporting.js';
import { support } from './support.js';
import { business } from './business.js';
// No client identity picker, persistent storage or offline command replay.
const $ = (id) => document.getElementById(id);
const panel = $('panel'),
  dialog = document.querySelector('dialog'),
  nav = document.querySelector('nav');
const label = {
  owner: 'Super Admin',
  session: 'Session only',
  personal_history: 'Personal security history',
  disabled: 'Disabled',
};
const activity = {
  report: 'Read subscription report',
  sign_in: 'Sign in',
  support_refused: 'Support access refused',
  logout: 'Sign out',
  history: 'Read security history',
  set_disabled: 'Revoke access',
  set_session: 'Grant session only',
  set_personal_history: 'Grant personal security history',
  change: 'Change staff access',
  expired: 'Session expired',
  session_changed: 'Session changed',
};
const date = (value) => new Date(value).toLocaleString();
let filters = {};
let billingAccount = '';
const billingPages = ['subscriptions', 'coupons', 'invoices', 'settlements'];
let countdown;
let generation = 0,
  selected,
  expiry,
  check,
  view,
  busy = false,
  page = 'staff';

function add(parent, tag, text, style) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (style) element.className = style;
  parent.append(element);
  return element;
}

function clear() {
  generation++;
  clearInterval(countdown);
  $('refresh').hidden = false;
  clearTimeout(expiry);
  clearTimeout(check);
  view = null;
  $('person').textContent = $('impact').textContent = '';
  dialog.close();
  $('business-dialog').close();
  $('business-dialog').replaceChildren();
  selected = null;
  panel.replaceChildren();
  nav.hidden = $('exit').hidden = true;
  busy = $('refresh').disabled = false;
  panel.setAttribute('aria-busy', 'false');
}

function lock(message) {
  clear();
  page = 'staff';
  filters = {};
  billingAccount = '';
  $('notice').textContent = message;
  add(panel, 'h1', 'Platform sign-in');
  const card = add(panel, 'article');
  add(card, 'h2', 'Verify your platform identity');
  add(
    card,
    'p',
    'Use a passkey or authenticator app through the separate platform sign-in service. Workspace sign-in cannot open this console.',
  );
  add(card, 'small', 'Local verification only. No identity provider is connected here.');
  $('refresh').textContent = 'Check session';
}

async function post(action) {
  const response = await fetch('/api/platform', {
    method: 'POST',
    cache: 'no-store',
    redirect: 'error',
    headers: { 'Content-Type': 'application/json', 'X-Omni-Request': '1' },
    body: JSON.stringify(action),
    signal: AbortSignal.timeout(6000),
  });
  if (!response.ok) throw response.status;
  return response.json();
}

function impact() {
  const permission = $('permission').value;
  $('duration').hidden = permission === 'disabled';
  const term =
    permission === 'disabled'
      ? 'Revoke access'
      : `${label[permission]} for ${$('hours').selectedOptions[0].text}`;
  $('impact').textContent =
    `${selected.badge} · ${term}. Existing sessions end immediately. No workspace access.`;
}

function manage(person) {
  selected = person;
  $('person').textContent = `${person.badge} · ${label[person.permission]}`;
  $('permission').value = person.permission === 'disabled' ? 'session' : person.permission;
  $('hours').value = '1';
  $('reason').value = 'review';
  impact();
  dialog.showModal();
}

function render(state, entries, data) {
  const owner = state.authority === 'owner';
  nav.hidden = $('exit').hidden = false;
  $('administration').hidden = !owner;
  $('reviews').hidden = state.authority !== 'personal_history';
  const history = page === 'audit';
  $('audit').hidden = state.authority === 'session';
  $('audit').textContent = owner ? 'Audit history' : 'My history';
  $('refresh').textContent = 'Refresh';
  nav.querySelectorAll('button').forEach((b) => b.removeAttribute('aria-current'));
  $(page).setAttribute('aria-current', 'page');
  if (page === 'support' || page === 'reviews') {
    if (state.private) nav.hidden = $('refresh').hidden = true;
    support({ panel, add, data, run: (command) => load({ ...command, command: 'support' }) });
    return;
  }
  if (page === 'analytics') {
    reporting({
      add,
      panel,
      data,
      filters,
      update: (dates) => {
        filters = { tab: filters.tab, ...dates };
        load();
      },
    });
    return;
  }
  if (data) {
    business({
      billingAccount,
      billingPages,
      focusBilling: (id, target) => {
        if (busy) return;
        billingAccount = id;
        page = target;
        load();
      },
      page,
      data,
      panel,
      add,
      fresh: Date.parse(state.freshUntil) > Date.now(),
      preview: (command) => post({ ...command, view: state.view }),
      commit: load,
      lock,
    });
    return;
  }
  add(panel, 'h1', history ? $('audit').textContent : 'Staff & security');
  const session = add(panel, 'article');
  add(session, 'span', `${state.badge} · ${label[state.authority]}`, 'tag');
  add(
    session,
    'h2',
    state.method === 'passkey' ? 'Passkey assertion verified' : 'Authenticator assertion verified',
  );
  add(session, 'small', `Verified ${date(state.verified)} · Session ends ${date(state.expires)}`);
  if (history) {
    const list = add(panel, 'article');
    add(list, 'h2', 'Recent security events');
    if (!entries.length) add(list, 'p', 'No events yet.');
    for (const event of entries) {
      const row = add(list, 'div', null, 'row');
      const info = add(row, 'div');
      const [prefix, action, workspace, resource] = event.event.split(':');
      const title =
        prefix === 'business'
          ? `Service ${action ?? 'request'} · ${(workspace && workspace !== '-' ? workspace : resource)?.slice(0, 8) ?? 'restricted'}`
          : (activity[event.event] ?? 'Other action');
      add(info, 'strong', `${event.actor}${event.target ? ' → ' + event.target : ''} · ${title}`);
      add(info, 'small', `${date(event.recorded)}${event.reason ? ' · ' + event.reason : ''}`);
      if (event.previous)
        add(
          info,
          'small',
          `Previous: ${label[event.previous]}${event.grant_end ? ' · Until ' + date(event.grant_end) : ''}`,
        );
      add(row, 'span', event.outcome, 'tag');
    }
  } else if (owner) {
    const list = add(panel, 'article');
    add(list, 'h2', 'Platform staff');
    add(
      list,
      'p',
      'Access is limited to each staff member’s own security information. Changes end their current sessions.',
    );
    const fresh = Date.parse(state.freshUntil) > Date.now();
    if (!fresh) add(list, 'p', 'Verify again before changing permissions.');
    if (!state.staff.length) add(list, 'p', 'No provisioned staff identities.');
    for (const person of state.staff) {
      const row = add(list, 'div', null, 'row');
      const info = add(row, 'div');
      add(info, 'strong', person.badge);
      const term = person.until
        ? Date.parse(person.until) <= Date.now()
          ? ' · Expired'
          : ' · Until ' + date(person.until)
        : '';
      add(info, 'small', label[person.permission] + term);
      const button = add(row, 'button', 'Manage');
      button.setAttribute('aria-label', 'Manage ' + person.badge);
      button.disabled = !fresh;
      button.onclick = () => manage(person);
    }
  }
}

async function load(action) {
  if (busy) return;
  const previous = view;
  clear();
  const current = generation;
  busy = $('refresh').disabled = true;
  panel.setAttribute('aria-busy', 'true');
  $('notice').textContent = 'Verifying access…';
  let confirmed = false;
  let receipt;
  try {
    if (action) {
      receipt = await post({ ...action, view: previous });
      if (current !== generation) return;
      if (action.command === 'logout') return lock('Signed out.');
      confirmed = true;
    }
    const state = await post({ command: 'state' });
    if (current !== generation) return;
    if (previous && previous !== state.view) return lock('Session changed. Check your identity.');
    view = state.view;
    let data;
    if (state.private) {
      billingAccount = '';
      page = 'support';
      data = receipt?.lease
        ? {
            ...receipt,
            snapshot: action.snapshot,
            binding: {
              case: action.case,
              account: action.account,
              lease: receipt.lease,
              ...(action.snapshot ? { snapshot: action.snapshot } : {}),
            },
          }
        : { private: true };
    } else if (page === 'support' || page === 'reviews') {
      data = await post({ command: 'support', op: page === 'support' ? 'queue' : 'reviews', view });
    } else if (page === 'analytics') {
      data = await post({ command: 'report', view, start: filters.start, end: filters.end });
    } else if (!['staff', 'audit'].includes(page)) {
      data = await post({ command: 'directory', view });
    }
    const events = page === 'audit' ? await post({ command: 'history', view }) : null;
    if (current !== generation) return;
    const remaining = Date.parse(state.expires) - Date.now();
    if (remaining <= 0) return lock('Session expired.');
    const fresh = Date.parse(state.freshUntil) > Date.now();
    render(state, events?.entries, data);
    // A revoked session is denied immediately on the server. Clear stale visible
    // projections even when the operator leaves a dialog open without acting.
    if (data?.lease) {
      function tick() {
        const seconds = Math.ceil((Date.parse(data.expires) - Date.now()) / 1000);
        if (seconds <= 0) return lock('Support session expired.');
        $('countdown').textContent =
          `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} remaining`;
      }
      countdown = setInterval(tick, 500);
      tick();
      if (current !== generation) return;
    }
    async function recheck() {
      try {
        if (data?.lease) {
          await post({
            command: 'support',
            view: state.view,
            op: 'pulse',
            case: data.binding.case,
            account: data.binding.account,
            lease: data.lease,
          });
          if (current === generation) check = setTimeout(recheck, 2000);
          return;
        }
        const next = await post({ command: 'state' });
        if (current !== generation) return;
        if (next.view !== state.view || next.private !== state.private)
          return lock('Session changed. Check your identity.');
        if (state.staff && fresh && Date.parse(state.freshUntil) <= Date.now())
          return lock('Verification expired for changes. Check your session again.');
        if (state.staff && JSON.stringify(next.staff) !== JSON.stringify(state.staff))
          return lock('Access changed. Refresh and review again.');
        check = setTimeout(recheck, 10000);
      } catch {
        if (current === generation) lock('Check your session again.');
      }
    }
    check = setTimeout(recheck, data?.lease ? 2000 : 10000);
    expiry = setTimeout(() => lock('Session expired.'), remaining);
    $('notice').textContent = confirmed
      ? action.command === 'support'
        ? (receipt.action ?? 'Access ended.')
        : action.command === 'confirm'
          ? receipt.delivery === 'mismatch'
            ? 'Payout mismatch. No money posted. Check Settlements.'
            : 'Service change saved.'
          : 'Staff access updated.'
      : 'Verified platform session';
    panel.setAttribute('aria-busy', 'false');
    busy = $('refresh').disabled = false;
  } catch (status) {
    if (current !== generation) return;
    lock(
      confirmed
        ? 'Change saved. Refresh to check access.'
        : status === 409
          ? 'Access changed. Refresh and review again.'
          : status === 403
            ? 'Not permitted. Verify access again.'
            : status === 401
              ? 'Platform verification required.'
              : action
                ? 'Outcome unknown. Check the session and audit history before retrying.'
                : 'Cannot verify access. Check your connection.',
    );
  }
}

$('permission').onchange = $('hours').onchange = impact;
$('cancel').onclick = () => dialog.close();
$('confirm').onclick = () =>
  load({
    command: 'change',
    target: selected.id,
    revision: selected.revision,
    permission: $('permission').value,
    reason: $('reason').value,
    hours: $('duration').hidden ? null : Number($('hours').value),
  });
$('refresh').onclick = () => load();
nav.querySelectorAll('button').forEach(
  (button) =>
    (button.onclick = () => {
      if (busy) return;
      if (!billingPages.includes(button.id)) billingAccount = '';
      page = button.id;
      load();
    }),
);
$('business-dialog').onclose = () => {
  if (!$('business-dialog').open) $('business-dialog').replaceChildren();
};
$('exit').onclick = () => load({ command: 'logout' });
window.addEventListener('offline', () => lock('Offline. Access locked.'));
window.addEventListener('pagehide', () => lock('Check your session again.'));
document.addEventListener('visibilitychange', () => {
  if (document.hidden) lock('Check your session again.');
});
load();
