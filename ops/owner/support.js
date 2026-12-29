const $ = (id) => document.getElementById(id);
const panel = $('panel');
const labels = {
  display: 'Read-only display check',
  repair: 'Display check and layout repair',
  restore: 'Backup and isolated restore',
  security: 'Security incident · unsafe display override',
  recovery: 'Recovery incident · suspected settings loss',
};
let generation = 0,
  view,
  expiry;
function add(parent, tag, text, style) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (style) el.className = style;
  parent.append(el);
  return el;
}
function reset(message) {
  clearTimeout(expiry);
  generation++;
  panel.replaceChildren();
  $('workspace').textContent = '';
  $('notice').textContent = message;
  view = null;
  $('retry').hidden = false;
}
function select(parent, name, items) {
  const input = add(add(parent, 'label', name), 'select');
  for (const [value, title] of items) add(input, 'option', title).value = value;
  return input;
}
function render(data) {
  $('workspace').textContent = data.name;
  add(panel, 'h1', 'Technical support');
  const card = add(panel, 'article');
  add(card, 'h2', data.paused ? 'Support access paused' : 'Open a ticket');
  add(
    card,
    'p',
    data.paused
      ? 'New tickets are unavailable while service access is paused. History and notices remain available.'
      : 'Allow the Super Admin to troubleshoot only this member’s display settings for up to 30 minutes. Close the ticket at any time to end access.',
  );
  if (data.members.length) {
    const target = select(
      card,
      'Affected member',
      data.members.map((name) => [name, name]),
    );
    const purpose = select(
      card,
      'Allowed work',
      ['display', 'repair', 'restore'].map((k) => [k, labels[k]]),
    );
    add(card, 'button', 'Open ticket', 'primary').onclick = () =>
      load({ op: 'open', member: target.value, purpose: purpose.value });
  } else if (!data.paused) add(card, 'p', 'No eligible members.');
  add(panel, 'h2', 'Tickets & incident notices');
  if (!data.cases.length) add(panel, 'p', 'No access history yet.');
  for (const item of data.cases) {
    const box = add(panel, 'article');
    const expired = Date.parse(item.deadline) <= Date.now();
    const status = item.closed ? 'Closed' : expired ? 'Expired' : 'Open';
    add(box, 'span', `${item.reference ?? 'Owner ticket'} · ${status}`, 'tag');
    add(box, 'h2', `${item.member} · ${labels[item.purpose]}`);
    add(box, 'p', `Access deadline: ${new Date(item.deadline).toLocaleString()}`);
    if (item.reference) {
      add(
        box,
        'p',
        `Exceptional access without a ticket. Independent review ${item.reviewed ? 'recorded' : 'pending'}.`,
        'warning',
      );
      if (!item.acknowledged)
        add(box, 'button', 'Acknowledge notice').onclick = () =>
          load({ op: 'acknowledge', case: item.id });
    } else if (!item.closed && !expired)
      add(box, 'button', 'Close ticket', 'danger').onclick = () =>
        load({ op: 'close', case: item.id });
    for (const event of item.events) {
      const row = add(box, 'div', null, 'row');
      add(row, 'strong', event.action);
      add(
        row,
        'small',
        `${event.actor} · ${event.mode} · ${new Date(event.time).toLocaleString()}`,
      );
    }
  }
}
async function load(action = { op: 'state' }) {
  const previous = view;
  reset('Checking owner session…');
  const current = generation;
  $('retry').hidden = true;
  $('refresh').disabled = true;
  try {
    const options = { cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(6000) };
    const context = await fetch('/api/owner-support', options);
    if (!context.ok) throw context.status;
    const identity = await context.json();
    if (generation !== current) return;
    if (previous && previous !== identity.view) throw 401;
    const result = await fetch('/api/owner-support', {
      ...options,
      method: 'POST',
      headers: {
        'X-Omni-Request': '1',
        'X-Omni-Context': identity.view,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(action),
    });
    if (!result.ok) throw result.status;
    const data = await result.json();
    if (generation !== current) return;
    view = identity.view;
    render(data);
    $('notice').textContent =
      action.op === 'state' ? 'Verified workspace owner' : 'Support history updated.';
    expiry = setTimeout(() => reset('Check your session to continue.'), 60000);
  } catch (error) {
    if (generation === current)
      reset(
        error === 409
          ? 'Check the current ticket before trying again.'
          : error === 401 || error === 403
            ? 'Fresh workspace owner verification required.'
            : 'Access locked. Refresh to check the last action.',
      );
  } finally {
    if (generation === current) $('refresh').disabled = false;
  }
}
$('refresh').onclick = $('retry').onclick = () => load();
for (const event of ['offline', 'pagehide'])
  window.addEventListener(event, () => reset('Access locked.'));
document.addEventListener('visibilitychange', () => {
  if (document.hidden) reset('Access locked.');
});
load();
