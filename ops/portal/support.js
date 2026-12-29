const scope = {
  display: 'Read-only display check',
  repair: 'Display check and layout repair',
  restore: 'Backup and isolated restore',
  security: 'Security · unsafe display override',
  recovery: 'Recovery · suspected settings loss',
};
const date = (value) => new Date(value).toLocaleString();
export function support({ panel, add, data, run }) {
  function button(parent, title, action, style = '') {
    const control = add(parent, 'button', title, style);
    control.type = 'button';
    control.onclick = action;
    return control;
  }
  function select(parent, label, choices) {
    const control = add(add(parent, 'label', label), 'select');
    for (const [id, name] of choices) add(control, 'option', name).value = id;
    return control;
  }
  if (data.private) {
    const card = add(panel, 'article');
    add(card, 'h2', 'Private access is locked');
    add(
      card,
      'p',
      'A support session is still active. Exit before returning to platform controls.',
    );
    button(card, 'Exit access', () => run({ op: 'exit' }), 'primary');
    return;
  }
  if (data.lease) {
    const banner = add(panel, 'article', null, 'access-banner');
    add(banner, 'span', `${data.actor} · Super Admin · ${data.workspace}`, 'tag');
    add(
      banner,
      'h2',
      data.mode === 'preview'
        ? `Read only · Viewing as ${data.member}`
        : data.mode === 'recovery'
          ? 'Recovery · Quarantine only'
          : 'Elevated action · Super Admin',
    );
    const row = add(banner, 'div', null, 'row');
    add(row, 'strong', 'Checking access…').id = 'countdown';
    button(row, 'Exit access', () => run({ op: 'exit' }));
    const box = add(panel, 'article');
    add(box, 'h2', scope[data.purpose]);
    add(box, 'p', `${data.member} · ${data.role} · ${data.workspace}`);
    if (data.mode === 'preview') {
      add(box, 'small', 'Visible to this member');
      add(box, 'h2', `Layout: ${data.layout}`);
      add(
        box,
        'p',
        'Only this member’s display preference is visible. Exit before requesting a separate change.',
        'warning',
      );
    } else {
      if (data.mode === 'recovery') {
        add(
          box,
          'p',
          data.snapshot
            ? 'Verify the sealed snapshot and restore this setting into quarantine. Live settings stay unchanged.'
            : 'Seal only the selected member’s layout. No sessions, access grants or billing data are copied.',
        );
      } else {
        add(
          box,
          'p',
          `Current: ${data.layout} → Proposed: ${data.proposed === 'Reset' ? 'Default (remove override)' : data.proposed}`,
          'warning',
        );
        add(
          box,
          'p',
          'This action will be recorded under your platform identity, not the member’s.',
        );
      }
      button(
        box,
        data.mode === 'recovery'
          ? data.snapshot
            ? 'Confirm isolated restore'
            : 'Confirm backup'
          : 'Confirm as Super Admin',
        () => run({ op: 'apply', ...data.binding }),
        'primary',
      );
    }
    return;
  }
  if (data.reviews) {
    add(panel, 'h1', 'Incident reviews');
    add(
      panel,
      'p',
      'Assigned closed or expired incidents only. No member settings or login rights.',
    );
    if (!data.reviews.length) add(panel, 'article', 'No pending reviews.');
    for (const item of data.reviews) {
      const box = add(panel, 'article');
      add(box, 'h2', item.reference);
      add(box, 'p', scope[item.purpose]);
      for (const e of item.events) add(box, 'p', `${date(e.time)} · ${e.actor} · ${e.action}`);
      button(
        box,
        'Record independent review',
        () => run({ op: 'review', case: item.id }),
        'primary',
      );
    }
    return;
  }
  add(panel, 'h1', 'Support access');
  add(
    panel,
    'p',
    'Only live owner tickets or documented security and recovery incidents allow private access.',
  );
  if (!data.cases.length) add(panel, 'article', 'No support tickets or incidents.');
  for (const item of data.cases) {
    const box = add(panel, 'article');
    const target = { account: item.account, case: item.id };
    const ended = item.closed || item.stale || Date.parse(item.deadline) <= Date.now();
    add(box, 'span', `${item.reference ?? 'Owner ticket'} · ${ended ? 'Ended' : 'Open'}`, 'tag');
    add(box, 'h2', `${item.name} · ${item.member}`);
    add(box, 'p', scope[item.purpose]);
    add(box, 'small', `Deadline: ${date(item.deadline)}`);
    if (item.reference)
      add(box, 'small', item.reviewed ? 'Independently reviewed' : 'Independent review required');
    if (item.verified) add(box, 'p', 'Restore verified in quarantine. No live changes.', 'warning');
    if (ended) continue;
    const actions = add(box, 'div', null, 'actions');
    if (['display', 'repair', 'security'].includes(item.purpose))
      button(actions, 'View as user', () => run({ op: 'preview', ...target }), 'primary');
    if (['repair', 'security'].includes(item.purpose)) {
      const choices = item.purpose === 'security' ? ['Reset'] : ['Comfortable', 'Compact', 'Reset'];
      const control = select(
        box,
        'Proposed layout',
        choices.map((name) => [name, name]),
      );
      button(box, 'Review elevated action', () =>
        run({ op: 'prepare', ...target, choice: control.value }),
      );
    }
    if (['restore', 'recovery'].includes(item.purpose) && !item.verified) {
      if (item.billing_changed)
        add(
          box,
          'p',
          'Billing changed after backup. Resolve this case and start a new authorized recovery.',
          'warning',
        );
      else if (item.reconciled === false)
        add(
          box,
          'p',
          'Recovery paused. Reconcile outstanding invoices, disputes and settlements before continuing.',
          'warning',
        );
      else if (!item.copy)
        button(actions, 'Review backup', () => run({ op: 'backup', ...target }), 'primary');
      else
        button(
          actions,
          'Review isolated restore',
          () => run({ op: 'restore', ...target, snapshot: item.copy }),
          'primary',
        );
    }
    button(add(box, 'div', null, 'actions'), 'Resolve case', () =>
      run({ op: 'resolve', ...target }),
    );
  }
  if (!data.accounts.length) return;
  const form = add(panel, 'details');
  add(form, 'summary', 'Document an exceptional incident');
  const box = add(form, 'article');
  add(
    box,
    'p',
    'Not for routine support. A ten-minute incident creates an immediate workspace owner notice and requires independent review.',
    'warning',
  );
  const account = select(
    box,
    'Affected workspace',
    data.accounts.map((a) => [a.id, a.name]),
  );
  const member = select(box, 'Affected member', []);
  account.onchange = () => {
    member.replaceChildren();
    for (const name of data.accounts.find((x) => x.id === account.value).members)
      add(member, 'option', name).value = name;
  };
  account.onchange();
  const purpose = select(box, 'Necessity and scope', [
    ['security', 'Unsafe display override · inspect or reset'],
    ['recovery', 'Suspected settings loss · isolate a backup'],
  ]);
  const reference = add(add(box, 'label', 'Incident reference'), 'input');
  reference.maxLength = 10;
  const hint = add(box, 'small');
  purpose.onchange = () => {
    hint.textContent = `Use ${purpose.value === 'security' ? 'SEC' : 'REC'}- followed by six digits.`;
  };
  purpose.onchange();
  button(
    add(box, 'div', null, 'actions'),
    'Open incident and notify owner',
    () => {
      if (
        !member.value ||
        !new RegExp(`^${purpose.value === 'security' ? 'SEC' : 'REC'}-[0-9]{6}$`).test(
          reference.value,
        )
      ) {
        reference.setCustomValidity(hint.textContent);
        reference.reportValidity();
        reference.setCustomValidity('');
        return;
      }
      run({
        op: 'incident',
        account: account.value,
        choice: purpose.value,
        member: member.value,
        reference: reference.value,
      });
    },
    'danger',
  );
}
