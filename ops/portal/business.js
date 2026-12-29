// Local service metadata only. All changes pass through a server preview and a separate confirmation.
const modules = ['Inbox', 'Automation', 'Reports', 'API'];
const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });
const money = (value) => currency.format(value / 100);
const list = (items) => (items.length ? items.join(', ') : 'None');
const periods = { once: 'One invoice', recurring: 'Fixed cycles', ongoing: 'Until revoked' };
const titles = {
  provision: 'New subscription',
  enroll: 'Enroll workspace',
  switch: 'Schedule plan',
  advance: 'Advance clock',
  invoice: 'Issue invoice',
  meter: 'Add usage',
  reverse: 'Reverse usage',
  cancel: 'Cancel subscription',
  reactivate: 'Reactivate',
  simulate: 'Simulate event',
  credit: 'Apply credit',
  redeliver: 'Retry event',
  defaults: 'Publish defaults',
  pin: 'Set template',
  notice: 'Schedule notice',
  retract: 'Retract notice',
  plan: 'Publish plan',
  partner: 'Save partner',
  link: 'Change assignment',
  flag: 'Change feature rule',
  create: 'Create workspace',
  transfer: 'Transfer ownership',
  rename: 'Rename workspace',
  contract: 'Change plan',
  lifecycle: 'Change workspace status',
  coupon: 'Issue coupon',
  amend: 'Edit coupon',
  revoke: 'Revoke coupon',
  delete: 'Delete permanently',
};
const descriptions = {
  subscriptions:
    'Local simulation · Advance each workspace separately. No external accounts or charges.',
  invoices:
    'Platform subscriptions only · Simulated INR amounts. See Settlements for payment history.',
  settlements:
    'Local merchant only · Verified events and journal entries. No subscriber sales or wallets.',
  defaults: 'Versioned workspace templates and local notices. No messages are sent.',
  workspaces: 'Manage service accounts without opening customer records.',
  plans: 'Set monthly and annual prices in INR. Existing subscriptions keep their version.',
  coupons: 'Super Admin only · One active discount per workspace.',
  partners: 'Partner terms and assignments never grant access to business records.',
  controls: 'Apply feature restrictions within existing plan entitlements.',
};

export function business({
  page,
  data,
  panel,
  add,
  preview,
  commit,
  fresh,
  lock,
  billingAccount,
  billingPages,
  focusBilling,
}) {
  const { plans, partners, owners, flags, blocked } = data;
  // A navigation filter only. Authorization and command targets remain server-checked.
  const accounts = data.accounts.filter((a) => !billingAccount || a.id === billingAccount);
  const coupons = data.coupons.filter((c) => !billingAccount || c.account_id === billingAccount);
  const invoices = data.invoices.filter((i) => !billingAccount || i.account === billingAccount);
  const find = (rows, id) => rows.find((r) => r.id === id);
  const planTitle = (p) => `${p.name} · v${p.version}`;
  const planOptions = plans.map((p) => [p.id, planTitle(p)]);
  const ownerOptions = owners.map((o) => [o.id, o.badge]);
  const active = accounts.filter((a) => a.status === 'active');
  const couponFor = (a) => coupons.find((c) => c.account_id === a.id && !c.revoked);
  const duration = (c) => (c.duration === 'recurring' ? `${c.cycles} cycles` : periods[c.duration]);
  const desc = (c) => `${c.percent}% · ${duration(c)}`;
  const dialog = document.getElementById('business-dialog');
  const card = (title, sub) => {
    const box = add(panel, 'article');
    add(box, 'h2', title);
    if (sub) add(box, 'p', sub);
    return box;
  };
  function button(parent, text, action, style = '') {
    const b = add(parent, 'button', text, style);
    b.type = 'button';
    b.onclick = action;
    return b;
  }
  function field(parent, label, options, value, attrs = {}) {
    const holder = add(parent, 'label', label);
    const input = add(holder, options ? 'select' : 'input');
    if (options)
      for (const opt of options) {
        const [id, title] = Array.isArray(opt) ? opt : [opt, opt];
        add(input, 'option', title).value = id;
      }
    Object.assign(input, { required: true, ...attrs });
    if (value !== undefined) input.value = value;
    return input;
  }
  function number(parent, label, value, min, max, step = '1') {
    return field(parent, label, null, value, { type: 'number', min, max, step });
  }
  const text = (parent, label, value = '') => field(parent, label, null, value, { maxLength: 48 });
  function pair(parent, key, value) {
    const r = add(parent, 'div', null, 'pair');
    add(r, 'small', key);
    add(r, 'strong', String(value));
  }
  function actions(parent) {
    return add(parent, 'div', null, 'actions');
  }
  const hero = add(panel, 'div', null, 'business-heading');
  const heading = add(hero, 'div');
  add(heading, 'h1', document.getElementById(page).textContent);
  add(heading, 'p', descriptions[page]);
  if (billingPages.includes(page) && data.accounts.length) {
    const scope = add(panel, 'article', null, 'billing-scope');
    const selector = field(
      scope,
      'Billing workspace',
      [['', 'All workspaces'], ...data.accounts.map((a) => [a.id, a.name])],
      billingAccount,
      { required: false },
    );
    selector.onchange = () => focusBilling(selector.value, page);
    if (billingAccount && !accounts.length) {
      add(scope, 'p', 'Workspace unavailable. Choose another workspace.');
      return;
    }
    const bar = actions(scope);
    for (const id of billingPages) {
      const tab = button(bar, document.getElementById(id).textContent, () =>
        focusBilling(billingAccount, id),
      );
      tab.setAttribute('aria-label', 'Billing: ' + tab.textContent);
      if (id === page) tab.setAttribute('aria-current', 'page');
    }
  }
  if (!fresh) add(panel, 'p', 'Verify again before approving a change.');
  function edit(kind, build, caption = '') {
    dialog.replaceChildren();
    add(dialog, 'span', 'SUPER ADMIN  /  LOCAL', 'tag');
    add(dialog, 'h2', titles[kind]).id = 'business-title';
    if (caption) add(dialog, 'p', caption);
    const form = add(dialog, 'form');
    const inputs = add(form, 'div', null, 'fields');
    const read = build(inputs);
    const reason = field(form, 'Reason', [
      ['setup', 'Account setup'],
      ['request', 'Business request'],
      ['policy', 'Platform policy'],
      ['correction', 'Correction'],
    ]);
    const message = add(form, 'p', null, 'warning');
    message.setAttribute('role', 'alert');
    const bar = actions(form);
    button(bar, 'Cancel', () => dialog.close());
    const next = add(bar, 'button', 'Review change', 'primary');
    next.disabled = !fresh;
    dialog.showModal();
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (next.disabled) return;
      const change = { kind, ...read() };
      const command = { command: 'preview', change, reason: reason.value, revision: data.revision };
      const chosen = [...form.querySelectorAll('select,input')]
        .filter(
          (input) =>
            !input.disabled &&
            !input.closest('[hidden]') &&
            (input.type !== 'checkbox' || input.checked),
        )
        .map((input) => [
          input.parentElement.firstChild.textContent,
          input.selectedOptions?.[0]?.text ??
            (input.type === 'checkbox' ? 'Included' : input.value),
        ]);
      next.disabled = true;
      message.textContent = 'Checking current terms…';
      try {
        const { review, impact, expires } = await preview(command);
        if (!dialog.open || !form.isConnected) return;
        form.remove();
        add(dialog, 'p', 'Review expires at ' + new Date(expires).toLocaleTimeString());
        const facts = add(dialog, 'div', null, 'facts');
        const discountAction = ['coupon', 'amend', 'revoke', 'delete'].includes(kind);
        for (const [key, value] of chosen) {
          if (discountAction && key !== 'Reason') continue;
          pair(facts, key, value);
        }
        const labels = {
          application: 'Discount use',
          phase: 'State',
          boundary: 'Boundary',
          usage_fee: 'Metered usage',
          tax: 'Tax',
          total: 'Invoice total',
          renewal: 'Renewal',
          cycle: 'Cycle',
          amount: 'Event amount',
          processor: 'Processing fee',
          expected: 'Expected payout',
          event: 'Event',
          audience: 'Audience',
          workspace: 'Workspace',
          status: 'Current status',
          before: 'Current features',
          after: 'Resulting features',
          changed_workspaces: 'Affected workspaces',
          linked_accounts: 'Linked workspaces',
          previous_owner: 'Previous owner',
          existing_contracts: 'Existing contracts',
          version: 'Plan version',
          plan: 'Plan',
          fee: 'Eligible fee',
          discount: 'Discount',
          net: 'Net fee per invoice',
          cadence: 'Interval',
          seats: 'Seat limit',
          contacts: 'Contact limit',
          percentage: 'Discount %',
          term: 'Duration',
          cycles: 'Cycles',
        };
        for (const [key, title] of Object.entries(labels)) {
          const value = impact[key];
          if (value == null) continue;
          if (discountAction && ['before', 'after', 'status'].includes(key)) continue;
          if (['create', 'contract'].includes(kind) && ['plan', 'version', 'cadence'].includes(key))
            continue;
          if (
            ['delete', 'revoke'].includes(kind) &&
            ['workspace', 'term', 'cycles', 'percentage'].includes(key)
          )
            continue;
          pair(
            facts,
            title,
            Array.isArray(value)
              ? list(value)
              : [
                    'fee',
                    'discount',
                    'net',
                    'usage_fee',
                    'tax',
                    'amount',
                    'processor',
                    'expected',
                    'total',
                  ].includes(key)
                ? money(value)
                : key === 'percentage'
                  ? `${value}%`
                  : key === 'term'
                    ? periods[value]
                    : value,
          );
        }
        const warning = {
          simulate:
            'Only the signed local receipt can post this event. A payout mismatch posts nothing.',
          invoice:
            'Only the plan fee is eligible for discounts. Issuing consumes one eligible cycle, even when nothing is due.',
          delete:
            'Irreversible. Remove this revoked coupon permanently from the account. Audit evidence remains.',
          revoke: 'Stop future use. The revoked coupon stays visible until separately deleted.',
          lifecycle:
            'Only active accounts receive features. Archived accounts cannot be reopened here.',
          transfer: 'Replace the owner on this service account. No customer login is issued.',
          contract: 'Trial dates stay unchanged. No payment or proration occurs.',
          coupon:
            'Only plan fees qualify. Usage and taxes may remain payable. Totals can change until invoicing.',
          amend: 'Start a new term on the next eligible invoice. Existing invoices do not change.',
        };
        add(
          dialog,
          'p',
          warning[kind] || 'Local service configuration only. No CRM permissions are granted.',
          'warning',
        );
        const controls = actions(dialog);
        button(controls, 'Cancel', () => dialog.close()).focus();
        button(
          controls,
          kind === 'delete'
            ? 'Confirm permanent deletion'
            : 'Confirm ' + titles[kind].toLowerCase(),
          () => {
            dialog.close();
            commit({ ...command, command: 'confirm', review });
          },
          kind === 'delete' ? 'danger' : 'primary',
        );
        dialog.scrollTop = 0;
      } catch (status) {
        if (!form.isConnected) return;
        if (status === 401 || status === 403)
          return lock('Verification required. Check your session again.');
        message.textContent =
          status === 422
            ? 'Check the names, rates, duration and limits.'
            : status === 409
              ? kind === 'delete'
                ? 'Check for a hold, a pending receipt, a payout mismatch or a dispute. Refresh before retrying.'
                : 'Conflict. Check for duplicate names, active coupons or stale terms. Refresh before retrying.'
              : 'Cannot verify this change. Check your session.';
        next.disabled = false;
      }
    };
  }
  function pricing(p) {
    edit(
      'plan',
      (box) => {
        const name = text(box, 'Plan name', p?.name);
        if (p) name.readOnly = true;
        const prices = add(box, 'div', null, 'two');
        const monthly = number(
          prices,
          'Monthly · INR',
          p ? p.monthly / 100 : '',
          0,
          100000000,
          '.01',
        );
        const annual = number(prices, 'Annual · INR', p ? p.annual / 100 : '', 0, 100000000, '.01');
        const trial = number(box, 'Trial days', p?.trial ?? 0, 0, 365);
        const seats = number(box, 'Seats', p?.seats ?? 1, 1, 100000);
        const contacts = number(box, 'Contacts', p?.contacts ?? 1000, 1, 100000000);
        const set = add(box, 'fieldset');
        add(set, 'legend', 'Feature bundle');
        const features = modules.map((m) =>
          field(set, m, null, m, {
            type: 'checkbox',
            required: false,
            checked: p?.features.includes(m) ?? false,
          }),
        );
        return () => ({
          name: name.value.trim(),
          monthly: Math.round(monthly.valueAsNumber * 100),
          annual: Math.round(annual.valueAsNumber * 100),
          trial: trial.valueAsNumber,
          seats: seats.valueAsNumber,
          contacts: contacts.valueAsNumber,
          features: features.filter((x) => x.checked).map((x) => x.value),
        });
      },
      p
        ? 'Publish a new version without changing existing contracts.'
        : 'Prices are entered in rupees, to the nearest paisa.',
    );
  }
  function contract(box, a) {
    const plan = field(box, 'Subscription plan', planOptions, a?.plan_id);
    const cadence = field(
      box,
      'Billing interval',
      [
        ['monthly', 'Monthly'],
        ['annual', 'Annual'],
      ],
      a?.cadence,
    );
    const details = add(box, 'small');
    function update() {
      const p = find(plans, plan.value);
      details.textContent = `${money(p[cadence.value])} · ${a ? 'No new trial' : p.trial + ' trial days'} · ${list(p.features)}`;
    }
    plan.onchange = cadence.onchange = update;
    update();
    return () => ({ plan: plan.value, cadence: cadence.value });
  }
  const subscription = (a) => data.subscriptions.find((s) => s.account === a.id);
  const pending = (id) => data.payments.some((x) => x.account === id && x.matched === null);
  const units = {
    AI: 'tokens',
    Voice: 'minutes',
    Messaging: 'messages',
    Storage: 'GB-days',
    API: 'requests',
  };
  function enroll(a) {
    edit(
      a ? 'enroll' : 'provision',
      (box) => {
        const name = !a && text(box, 'Workspace name');
        const owner = !a && field(box, 'Verified business owner', ownerOptions);
        const read = !a && contract(box);
        const tax = number(box, 'Illustrative tax %', 0, 0, 100, '0.01');
        const fee = number(box, 'Processing fee %', 0, 0, 100, '0.01');
        return () => ({
          ...(a ? { account: a.id } : { name: name.value.trim(), owner: owner.value, ...read() }),
          tax_bps: Math.round(tax.valueAsNumber * 100),
          fee_bps: Math.round(fee.valueAsNumber * 100),
        });
      },
      `${a?.name ?? 'New workspace'} · Local dates advance only on confirmation. No invitation is sent.`,
    );
  }
  if (page === 'subscriptions') {
    if (!plans.length || !owners.length)
      card('Setup required', 'Publish a plan and verify a workspace owner first.');
    else if (!billingAccount) button(hero, 'New subscription', () => enroll(null), 'primary');
    for (const a of accounts) {
      const s = subscription(a),
        account = a.id;
      const plan = find(plans, a.plan_id);
      const box = card(
        a.name,
        `${planTitle(plan)} · ${money(plan[a.cadence])} ${a.cadence} · ${a.status}`,
      );
      if (!s) {
        if (a.status === 'active') button(actions(box), 'Enroll workspace', () => enroll(a));
        continue;
      }
      const { phase, cycle } = s;
      pair(box, `Cycle ${cycle} · ${s.today}`, phase);
      pair(box, 'Local invitation', s.provisioned ? `Recorded · ${s.provisioned}` : 'Not issued');
      pair(box, 'Tax / processing', `${s.tax_bps / 100}% / ${s.fee_bps / 100}%`);
      if (s.next_plan)
        pair(box, 'Next plan', `${planTitle(find(plans, s.next_plan))} · ${s.next_cadence}`);
      if (couponFor(a)) pair(box, 'Discount', desc(couponFor(a)));
      const next = { trial: 'Trial ends', current: 'Renews', open: 'Due', grace: 'Grace ends' }[
        phase
      ];
      if (next) pair(box, next, s.boundary);
      if (['trial', 'ready'].includes(phase)) pair(box, 'Unbilled usage', money(s.usage));
      if (['open', 'grace', 'suspended'].includes(phase))
        add(box, 'p', 'See Invoices for collection and credits.');
      if (pending(account)) add(box, 'p', 'Retry the pending event in Settlements.');
      if (a.status !== 'active' || pending(account)) continue;
      const bar = actions(box);
      const change = (kind, label, note = '', extra = {}) =>
        button(bar, label, () =>
          edit(kind, () => () => ({ account, ...extra }), `${a.name} · ${note}`),
        );
      if (next)
        change(
          'advance',
          next + ' → ' + s.boundary,
          'Move the simulation to this boundary. This cannot be undone.',
        );
      if (phase === 'ready')
        change('invoice', 'Issue invoice', 'Post the reviewed amounts once for this cycle.', {
          cycle,
        });
      if (['trial', 'current'].includes(phase) && !couponFor(a))
        button(bar, 'Schedule plan', () =>
          edit(
            'switch',
            (box) => {
              const read = contract(box, a);
              return () => ({ account, ...read() });
            },
            `${a.name} · Effective ${s.boundary}. Replaces any scheduled change.`,
          ),
        );
      if (['trial', 'ready'].includes(phase)) {
        button(bar, 'Add usage', () =>
          edit(
            'meter',
            (box) => {
              const category = field(
                box,
                'Meter',
                Object.entries(units).map(([k, v]) => [k, k + ' · ' + v]),
              );
              const count = number(box, 'Units', 1, 1, 1000000);
              return () => ({
                account,
                category: category.value,
                units: count.valueAsNumber,
                request: crypto.randomUUID(),
              });
            },
            `${a.name} · Cycle ${cycle} · Rate card v1`,
          ),
        );
        for (const m of data.meter.filter(
          (m) =>
            m.account === account &&
            m.cycle === cycle &&
            !m.reversal &&
            !data.meter.some((x) => x.reversal === m.id),
        ))
          change(
            'reverse',
            `Reverse ${m.units} ${units[m.category]} · ${money(m.rate * m.units)}`,
            `Offset usage entry ${m.id}`,
            { request: crypto.randomUUID(), ref: m.id },
          );
      }
      if (['trial', 'ready', 'current'].includes(phase) && (!s.usage || phase === 'current'))
        change(
          'cancel',
          'Cancel subscription',
          'End access now and revoke unused discounts. History remains.',
        );
      if (phase === 'cancelled')
        change('reactivate', 'Reactivate', 'New billing cycle, no repeat trial.');
    }
  }
  const reference = (i) => `${find(accounts, i.account).name} · Cycle ${i.cycle}`;
  function simulate(parent, i, event, label) {
    button(parent, label, () =>
      edit(
        event === 'credit' ? 'credit' : 'simulate',
        (box) => {
          const limit =
            event === 'credit'
              ? i.due
              : event === 'payout'
                ? null
                : ['dispute', 'refund'].includes(event)
                  ? i.available
                  : undefined;
          const amount =
            limit === undefined
              ? null
              : number(
                  box,
                  'Amount · INR',
                  (limit ?? i.unsettled) / 100,
                  limit ? 0.01 : -1e11,
                  limit ? limit / 100 : 1e11,
                  '0.01',
                );
          return () => ({
            account: i.account,
            invoice: i.id,
            request: crypto.randomUUID(),
            ...(event === 'credit' ? {} : { event }),
            amount: amount ? Math.round(amount.valueAsNumber * 100) : null,
          });
        },
        `${reference(i)} · ${label} · No real money moves.`,
      ),
    );
  }
  if (page === 'invoices' || page === 'settlements') {
    if (!invoices.length)
      card('No invoices', 'Use Subscriptions to advance past trial and issue an invoice.');
    for (const i of invoices) {
      const a = find(accounts, i.account),
        s = subscription(a);
      const editable = a.status === 'active' && !pending(a.id);
      if (page === 'invoices') {
        const status = i.due
          ? s.phase === 'suspended'
            ? 'Overdue'
            : 'Outstanding'
          : !i.total
            ? 'Zero due'
            : i.paid
              ? 'Paid'
              : 'Credited';
        const box = card(
          reference(i),
          `${i.issued} · ${planTitle(find(plans, i.plan_id))} · ${i.cadence} · ${i.merchant}`,
        );
        add(box, 'span', status, 'tag');
        pair(box, 'Plan fee', money(i.fee));
        if (i.coupon_ref) pair(box, `Discount · ${i.percent}%`, '−' + money(i.discount));
        pair(box, 'Usage', money(i.usage_fee));
        pair(box, `Tax · ${i.tax_bps / 100}%`, money(i.tax));
        if (i.coupon_ref)
          pair(
            box,
            'Coupon term',
            `${periods[i.coupon_duration]} · ${i.coupon_cycle}${i.coupon_cycles ? ' of ' + i.coupon_cycles : ''}`,
          );
        pair(box, 'Invoice total', money(i.total));
        pair(box, 'Credit / collected', money(i.credited) + ' / ' + money(i.paid));
        pair(box, i.due ? `Balance · due ${s.boundary}` : 'Balance', money(i.due));
        if (editable && i.due) {
          const bar = actions(box);
          simulate(bar, i, 'payment', 'Record payment');
          simulate(bar, i, 'failure', 'Payment failed');
          simulate(bar, i, 'credit', 'Apply credit');
        }
        const details = add(box, 'details');
        add(details, 'summary', 'Invoice ID and metered units');
        add(details, 'small', i.id);
        for (const m of data.meter.filter((m) => m.account === i.account && m.cycle === i.cycle))
          pair(
            details,
            `${m.category} · v${m.rate_version}`,
            `${m.units} ${units[m.category]} × ${money(m.rate)}`,
          );
      } else {
        const box = card(reference(i), `${i.merchant} · ${i.issued} · INR`);
        pair(box, 'Cash collected', money(i.paid));
        pair(box, 'Refunds / chargebacks', money(i.refunded) + ' / ' + money(i.lost));
        pair(box, 'Processing fees', money(i.fees));
        pair(box, 'Net cash including tax', money(i.net));
        pair(box, 'Net revenue after tax and fees', money(i.net_revenue));
        pair(box, 'Disputed', money(i.held));
        pair(box, 'Settled', money(i.settled));
        pair(box, i.unsettled < 0 ? 'Clawback balance' : 'Unsettled', money(i.unsettled));
        const bar = actions(box);
        if (editable) {
          if (i.held) {
            simulate(bar, i, 'release', 'Release hold');
            simulate(bar, i, 'chargeback', 'Lose dispute');
          } else {
            if (i.unsettled) simulate(bar, i, 'payout', 'Match payout');
            if (
              i.available &&
              data.payments.find((x) => x.invoice_id === i.id && x.kind === 'payout')?.matched !==
                false
            ) {
              simulate(bar, i, 'refund', 'Refund');
              simulate(bar, i, 'dispute', 'Open dispute');
            }
          }
        }
        for (const x of data.payments.filter((x) => x.invoice_id === i.id)) {
          pair(
            box,
            `${x.kind} · ${new Date(x.created).toLocaleString()}`,
            `${money(x.amount)} · ${x.matched === null ? 'Pending' : x.matched ? 'Verified' : 'Mismatch'}`,
          );
          if (x.matched === null && a.status === 'active')
            button(box, 'Retry ' + x.kind, () =>
              edit('redeliver', () => () => ({ request: x.id, account: x.account }), reference(i)),
            );
          if (x.matched === false)
            add(box, 'small', 'Expected ' + money(x.expected) + '. No posting made.', 'warning');
        }
        const details = add(box, 'details');
        add(details, 'summary', 'Journal · debit → credit');
        for (const j of data.ledger.filter((j) => j.invoice_id === i.id))
          pair(details, `${j.debit} → ${j.credit}`, money(j.amount));
      }
    }
  }
  function workspace(a) {
    const plan = find(plans, a.plan_id);
    const item = card(
      a.name,
      `${planTitle(plan)} · ${money(plan[a.cadence])} / ${a.cadence === 'annual' ? 'year' : 'month'}`,
    );
    pair(item, 'Status', a.status);
    pair(item, 'Business owner', find(owners, a.owner_id)?.badge ?? 'Verification required');
    pair(item, 'Enabled', list(a.effective));
    pair(item, 'Agency / reseller', find(partners, a.partner_id)?.name ?? 'Not assigned');
    const s = subscription(a);
    if (s) pair(item, 'Subscription', `${s.phase} · cycle ${s.cycle}`);
    if (s?.phase === 'trial') pair(item, 'Trial ends', s.boundary);
    else if (!s && a.trial_end)
      pair(item, 'Trial ends', new Date(a.trial_end).toLocaleDateString());
    if (couponFor(a)) pair(item, 'Discount terms', desc(couponFor(a)));
    if (a.status === 'archived') return;
    const bar = actions(item);
    const change = (kind, build, caption = a.name) =>
      edit(
        kind,
        (box) => {
          const read = build(box);
          return () => ({ account: a.id, ...read() });
        },
        caption,
      );
    button(bar, 'Manage billing', () => focusBilling(a.id, 'subscriptions'), 'primary');
    button(bar, 'Rename', () =>
      change('rename', (box) => {
        const name = text(box, 'New name', a.name);
        return () => ({ name: name.value.trim() });
      }),
    );
    if (owners.some((o) => o.id !== a.owner_id))
      button(bar, 'Transfer owner', () =>
        change('transfer', (box) => {
          const owner = field(
            box,
            'Verified recipient',
            ownerOptions.filter(([id]) => id !== a.owner_id),
          );
          return () => ({ owner: owner.value });
        }),
      );
    if (a.status === 'active' && !couponFor(a) && !subscription(a))
      button(bar, 'Change plan', () => change('contract', (box) => contract(box, a)));
    if (partners.length)
      button(bar, 'Assign partner', () =>
        change('link', (box) => {
          const partner = field(
            box,
            'Partner',
            [['none', 'Not assigned'], ...partners.map((p) => [p.id, p.name])],
            a.partner_id ?? 'none',
          );
          return () => ({ ref: partner.value === 'none' ? null : partner.value });
        }),
      );
    const status = (title, value) =>
      button(bar, title, () =>
        change('lifecycle', (box) => {
          const status = field(box, 'New status', [[value, title]]);
          return () => ({ status: status.value });
        }),
      );
    if (a.status === 'active') status('Suspend', 'suspended');
    else status('Reactivate', 'active');
    if (s && s.phase !== 'cancelled')
      add(item, 'small', 'Cancel the subscription before archiving.');
    else if (
      pending(a.id) ||
      invoices.some((i) => i.account === a.id && (i.due || i.held || i.unsettled))
    )
      add(item, 'small', 'Resolve open balances and payment events before archiving.');
    else status('Archive', 'archived');
    if (couponFor(a)) add(item, 'small', 'Revoke the current coupon before changing the plan.');
  }
  if (page === 'workspaces') {
    if (plans.length && owners.length)
      button(
        hero,
        'Create workspace',
        () =>
          edit('create', (box) => {
            const name = text(box, 'Workspace name');
            const owner = field(box, 'Verified business owner', ownerOptions);
            const read = contract(box);
            return () => ({ name: name.value.trim(), owner: owner.value, ...read() });
          }),
        'primary',
      );
    else card('Setup required', 'A published plan and a verified business owner are required.');
    if (!accounts.length) card('No workspaces yet', 'Created accounts will appear here.');
    const search = field(panel, 'Find workspace', null, '', {
      type: 'search',
      required: false,
      placeholder: 'Workspace name',
    });
    const cards = accounts.map((a) => {
      workspace(a);
      return panel.lastChild;
    });
    search.oninput = () =>
      cards.forEach(
        (c, i) =>
          (c.hidden = !accounts[i].name.toLowerCase().includes(search.value.trim().toLowerCase())),
      );
  }
  if (page === 'plans') {
    button(hero, 'New plan', () => pricing(), 'primary');
    if (!plans.length)
      card('No plans yet', 'Set both monthly and annual prices to publish a plan.');
    for (const p of plans) {
      const item = card(planTitle(p), list(p.features));
      pair(item, 'Monthly', money(p.monthly));
      pair(item, 'Annual', money(p.annual));
      pair(item, 'Trial', p.trial + ' days');
      pair(item, 'Quotas', `${p.seats} seats · ${p.contacts} contacts`);
      pair(item, 'Workspaces', accounts.filter((a) => a.plan_id === p.id).length);
      button(actions(item), 'New version', () => pricing(p));
    }
  }
  if (page === 'partners') {
    const partner = (p) =>
      edit('partner', (box) => {
        const name = text(box, 'Name', p?.name);
        const type = field(box, 'Type', ['Agency', 'Reseller'], p?.kind);
        const brand = text(box, 'Brand', p?.brand);
        const commission = number(box, 'Commission %', p?.commission ?? 0, 0, 100, '0.000001');
        return () => ({
          ref: p?.id ?? null,
          name: name.value.trim(),
          type: type.value,
          brand: brand.value.trim(),
          commission: commission.value,
        });
      });
    button(hero, 'Add partner', () => partner(), 'primary');
    if (!partners.length)
      card('No partners yet', 'Add a partner here, then assign it from Workspaces.');
    for (const p of partners) {
      const item = card(p.name, `${p.kind} · ${p.brand} · ${p.commission}% commission`);
      pair(
        item,
        'Assigned',
        list(accounts.filter((a) => a.partner_id === p.id).map((a) => a.name)),
      );
      button(actions(item), 'Edit terms', () => partner(p));
    }
  }
  const options = [
    ['global', 'All workspaces'],
    ...plans.map((p) => ['plan:' + p.id, planTitle(p)]),
    ...accounts.map((a) => ['account:' + a.id, a.name]),
  ];
  if (page === 'defaults') {
    const preset = (item) => `v${item.version} · ${item.accent} · ${item.density}`;
    function publish(item) {
      edit(
        'defaults',
        (box) => {
          const accent = field(box, 'Accent', ['Ocean', 'Grove', 'Iris', 'Slate'], item?.accent);
          const density = field(box, 'Layout', ['Comfortable', 'Compact'], item?.density);
          return () => ({ accent: accent.value, density: density.value });
        },
        'Publish a new default version. Pinned workspace templates remain unchanged.',
      );
    }
    button(hero, 'New template', () => publish(data.presets[0]), 'primary');
    const templates = card(
      'Workspace templates',
      data.presets.length ? 'Default: ' + preset(data.presets[0]) : 'No default published yet.',
    );
    for (const t of data.presets.slice(1)) {
      const row = add(templates, 'div', null, 'row');
      add(row, 'strong', preset(t));
      button(row, 'Use as new default', () => publish(t));
    }
    if (data.presets.length)
      for (const a of accounts.filter((a) => a.status !== 'archived')) {
        const row = add(templates, 'div', null, 'row');
        const info = add(row, 'div');
        add(info, 'strong', a.name);
        add(
          info,
          'small',
          a.preset_id ? preset(find(data.presets, a.preset_id)) : 'Follows default',
        );
        button(row, 'Set template', () =>
          edit(
            'pin',
            (box) => {
              const choice = field(
                box,
                'Template',
                [['default', 'Follow default'], ...data.presets.map((t) => [t.id, preset(t)])],
                a.preset_id ?? 'default',
              );
              return () => ({
                account: a.id,
                ref: choice.value === 'default' ? null : choice.value,
              });
            },
            a.name,
          ),
        );
      }
    const notices = card(
      'Service notices',
      'Audience is fixed at confirmation. Refresh to check scheduled and expired notices.',
    );
    if (active.length)
      button(actions(notices), 'New notice', () =>
        edit(
          'notice',
          (box) => {
            const audience = field(box, 'Target', options);
            const message = field(box, 'Notice', null, '', { maxLength: 160 });
            const delay = number(box, 'Start after (hours)', 0, 0, 720);
            const hours = number(box, 'Visible for (hours)', 24, 1, 720);
            return () => {
              const [scope, ref] = audience.value.split(':');
              return {
                scope,
                ref: ref ?? null,
                message: message.value.trim(),
                delay: delay.valueAsNumber,
                hours: hours.valueAsNumber,
              };
            };
          },
          'Local schedule only. Choose an audience with at least one active workspace.',
        ),
      );
    for (const n of data.notices) {
      const item = card(
        n.message,
        `${n.phase} · ${new Date(n.starts).toLocaleString()} – ${new Date(n.ends).toLocaleString()}`,
      );
      pair(item, 'Audience', list(n.audience.map((id) => find(accounts, id).name)));
      if (['Scheduled', 'Active'].includes(n.phase))
        button(actions(item), 'Retract', () =>
          edit('retract', () => () => ({ ref: n.id }), n.message),
        );
    }
  }
  if (page === 'controls') {
    const scope = field(panel, 'Scope', options);
    function controls() {
      panel.querySelectorAll('article').forEach((x) => x.remove());
      const [layer, id] = scope.value.split(':');
      for (const feature of modules) {
        const block =
          layer === 'global'
            ? blocked.includes(feature)
            : flags.some((f) => f.feature === feature && f.scope === layer && f.scope_id === id);
        const item = card(
          feature,
          block ? 'Blocked at this scope' : 'Follows plan and other restrictions',
        );
        const eligible = accounts.filter(
          (a) =>
            (layer === 'global' || (layer === 'plan' ? a.plan_id === id : a.id === id)) &&
            a.effective.includes(feature),
        );
        pair(item, 'Currently enabled', list(eligible.map((a) => a.name)));
        button(actions(item), block ? 'Remove restriction' : 'Block feature', () =>
          edit(
            'flag',
            (box) => {
              add(
                box,
                'p',
                block
                  ? 'Remove this restriction only. Other restrictions stay in effect.'
                  : 'Block this feature within the selected scope.',
              );
              return () => ({ scope: layer, ref: id ?? null, feature, block: !block });
            },
            `${scope.selectedOptions[0].text} · ${feature} · ${block ? 'Remove restriction' : 'Block'}`,
          ),
        );
      }
    }
    scope.onchange = controls;
    controls();
  }
  if (page === 'coupons') {
    const eligible = active.filter(
      (a) => !couponFor(a) && !subscription(a)?.next_plan && subscription(a)?.phase !== 'cancelled',
    );
    function issue(c) {
      const items = c ? [find(accounts, c.account_id)] : eligible;
      edit(
        c ? 'amend' : 'coupon',
        (box) => {
          const account = field(
            box,
            'Workspace',
            items.map((a) => [a.id, a.name]),
          );
          const subtitle = add(box, 'small');
          function price() {
            const a = find(accounts, account.value),
              p = find(plans, a.plan_id);
            subtitle.textContent = `${planTitle(p)} · ${money(p[a.cadence])} · ${a.cadence}`;
          }
          account.onchange = price;
          price();
          const percent = number(box, 'Discount %', c?.percent ?? 10, '0.000001', 100, '0.000001');
          const preset = actions(box);
          for (const n of [10, 25, 50, 100]) button(preset, n + '%', () => (percent.value = n));
          const term = field(box, 'Duration', Object.entries(periods), c?.duration);
          const cycles = number(box, 'Billing cycles', c?.cycles ?? 3, 1, 1200);
          term.onchange = () =>
            (cycles.parentElement.hidden = cycles.disabled = term.value !== 'recurring');
          term.onchange();
          return () => ({
            account: account.value,
            ref: c?.id ?? null,
            percent: percent.value,
            duration: term.value,
            cycles: cycles.disabled ? null : cycles.valueAsNumber,
          });
        },
        'Custom rate up to 100%. Review the eligible fee before authorizing.',
      );
    }
    if (eligible.length) button(hero, 'Create coupon', () => issue(), 'primary');
    else
      card(
        'No eligible workspaces',
        'Choose an active account without an existing coupon. Discounts cannot stack.',
      );
    for (const c of coupons) {
      const a = find(accounts, c.account_id);
      const item = card(
        a.name,
        `${desc(c)} · ${c.revoked ? 'Revoked' : 'Authorized'} · ${c.id.slice(0, 8)}`,
      );
      const bar = actions(item);
      if (c.consumed) pair(item, 'Invoices applied', c.consumed);
      if (!c.revoked && a.status === 'active') button(bar, 'Edit coupon', () => issue(c));
      const kind = c.revoked ? 'delete' : 'revoke';
      button(
        bar,
        titles[kind],
        () =>
          edit(
            kind,
            (box) => {
              add(
                box,
                'p',
                c.revoked
                  ? 'This cannot be undone.'
                  : 'Cancel future discounts without deleting this coupon.',
              );
              return () => ({ ref: c.id, account: a.id });
            },
            `${a.name} · ${desc(c)} · ${c.id.slice(0, 8)}`,
          ),
        c.revoked ? 'danger' : '',
      );
    }
    if (!coupons.length) card('No coupons', 'Authorized and revoked coupons will appear here.');
  }
}
