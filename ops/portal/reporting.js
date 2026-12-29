// Commercial projection only. Dates are simulated invoice dates, not receipt timestamps.
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });
const money = (value) => (value === null ? 'Unavailable' : inr.format(value / 100));
const ratio = (value) => (value === null ? 'Unavailable' : value + '%');
const colors = ['#6556db', '#0d9488', '#dc8a28', '#b85c89', '#5682dd', '#9d70bf', '#7c899e'];
const labels = {
  current: 'Current',
  trial: 'Trial',
  open: 'Awaiting payment',
  grace: 'Grace',
  suspended: 'Suspended',
  cancelled: 'Cancelled',
  ready: 'Ready to bill',
};
const unitNames = {
  AI: 'tokens',
  Voice: 'minutes',
  Messaging: 'messages',
  Storage: 'GB-days',
  API: 'requests',
};
function svg(parent, tag, attrs, text) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  if (text) element.textContent = text;
  parent.append(element);
  return element;
}

export function reporting({ add, panel, data: d, filters, update }) {
  const root = add(panel, 'div', null, 'analytics');
  const button = (box, label, fn, style) => {
    const b = add(box, 'button', label, style);
    b.type = 'button';
    b.onclick = fn;
    return b;
  };
  function pair(box, label, value) {
    const line = add(box, 'div', null, 'pair');
    add(line, 'small', label);
    add(line, 'strong', String(value));
  }
  function card(box, title) {
    const section = add(box, 'article');
    add(section, 'h2', title);
    return section;
  }
  function metric(box, label, value, caption) {
    const tile = add(box, 'article');
    add(tile, 'small', label);
    add(tile, 'strong', String(value));
    add(tile, 'small', caption);
  }
  function table(box, title, columns, rows) {
    const wrap = add(box, 'div', null, 'sheet');
    wrap.tabIndex = 0;
    wrap.setAttribute('role', 'region');
    wrap.setAttribute('aria-label', title);
    const grid = add(wrap, 'table');
    grid.setAttribute('aria-label', title);
    const header = add(add(grid, 'thead'), 'tr');
    for (const name of columns) add(header, 'th', name).scope = 'col';
    const body = add(grid, 'tbody');
    for (const values of rows) {
      const row = add(body, 'tr');
      values.forEach((value, i) => {
        add(row, 'td', String(value)).dataset.column = columns[i];
      });
    }
  }
  const top = add(root, 'div', null, 'business-heading');
  const heading = add(top, 'div');
  add(heading, 'h1', 'Subscription overview');
  add(
    heading,
    'small',
    'Local simulation · INR · Updated ' + new Date(d.generated).toLocaleString(),
  );
  const tabs = add(top, 'div', null, 'segments');
  const range = add(root, 'form', null, 'report-range');
  function date(label, value) {
    const field = add(add(range, 'label', label), 'input');
    Object.assign(field, { type: 'date', required: true, value });
    return field;
  }
  const start = date('From', d.start),
    end = date('Through', d.end);
  add(range, 'button', 'Apply dates', 'primary');
  button(range, 'Reset dates', () => update({}));
  const info = add(range, 'small', 'Invoice dates · up to 366 days');
  info.setAttribute('role', 'status');
  range.onsubmit = (e) => {
    e.preventDefault();
    const days = (end.valueAsNumber - start.valueAsNumber) / 86400000;
    if (days < 0 || days > 365 || start.value.length !== 10 || end.value.length !== 10) {
      info.textContent = 'Select 1–366 days in order.';
      return;
    }
    update({ start: start.value, end: end.value });
  };
  const body = add(root, 'div');
  const t = d.totals;
  const count = d.directory.length;
  function overview() {
    add(body, 'h2', 'Current subscriptions');
    const stats = add(body, 'div', null, 'metrics');
    metric(
      stats,
      'Subscribers',
      count,
      `${d.phases.trial} on trial · ${d.phases.cancelled} cancelled`,
    );
    metric(stats, 'Active', d.active, `${d.paidActive} with paid invoices`);
    metric(stats, 'Monthly recurring', money(d.mrr), 'MRR · after discounts');
    metric(stats, 'Annual recurring', money(d.arr), 'ARR · excludes usage');
    const charts = add(body, 'div', null, 'chart-grid');
    const chart = card(charts, 'Invoices by month');
    const legend = add(chart, 'div', null, 'legend');
    add(legend, 'span', 'Billed');
    add(legend, 'span', 'Collected');
    if (!d.invoices) add(chart, 'p', 'No invoices issued in this period.');
    else {
      const plot = svg(chart, 'svg', { viewBox: '0 0 520 208', 'aria-hidden': true });
      const maximum = Math.max(1, ...d.trend.map((row) => row.billed));
      const step = 448 / d.trend.length;
      for (let j = 0; j <= 4; j++) {
        const y = 14 + 40 * j;
        svg(plot, 'line', { x1: 68, x2: 518, y1: y, y2: y, stroke: 'var(--edge)' });
        svg(
          plot,
          'text',
          { x: 61, y: y + 4, 'text-anchor': 'end' },
          new Intl.NumberFormat('en-IN', { notation: 'compact', maximumFractionDigits: 1 }).format(
            (maximum * (4 - j)) / 400,
          ),
        );
      }
      d.trend.forEach((row, index) => {
        const x = 68 + step * (index + 0.5),
          width = Math.min(23, step * 0.35);
        ['billed', 'paid'].forEach((key, j) => {
          const height = (160 * row[key]) / maximum;
          svg(plot, 'rect', {
            x: x + (j ? 1 : -width - 1),
            y: 174 - height,
            width,
            height,
            fill: colors[j],
            rx: 3,
          });
        });
        const date = new Date(row.month + '-01T00:00:00Z');
        svg(
          plot,
          'text',
          { x, y: 196, 'text-anchor': 'middle' },
          date.toLocaleString('en-GB', { month: 'short', timeZone: 'UTC' }),
        );
      });
      const details = add(chart, 'details');
      add(details, 'summary', 'Monthly data table');
      table(
        details,
        'Invoice cohorts',
        ['Month', 'Invoices', 'Billed', 'Collected', 'Settled'],
        d.trend.map((x) => [x.month, x.invoices, money(x.billed), money(x.paid), money(x.settled)]),
      );
    }
    const mix = card(charts, 'Subscription states');
    if (count) {
      const ring = svg(mix, 'svg', { viewBox: '0 0 160 146', 'aria-hidden': true });
      ring.classList.add('ring');
      let offset = 0;
      Object.keys(labels).forEach((key, i) => {
        const n = d.phases[key];
        if (!n) return;
        const size = (100 * n) / count;
        svg(ring, 'circle', {
          cx: 80,
          cy: 73,
          r: 58,
          fill: 'none',
          stroke: colors[i],
          'stroke-width': 19,
          pathLength: 100,
          'stroke-dasharray': `${size} ${100 - size}`,
          'stroke-dashoffset': -offset,
          transform: 'rotate(-90 80 73)',
        });
        offset += size;
      });
      svg(
        ring,
        'text',
        { x: 80, y: 82, 'text-anchor': 'middle', class: 'ring-total' },
        String(count),
      );
    }
    Object.keys(labels).forEach((key, i) => {
      if (!d.phases[key]) return;
      const entry = add(mix, 'div', null, 'state-key');
      const mark = svg(entry, 'svg', { width: 12, height: 12, 'aria-hidden': true });
      svg(mark, 'circle', { cx: 6, cy: 6, r: 5, fill: colors[i] });
      add(entry, 'small', labels[key]);
      add(entry, 'strong', String(d.phases[key]));
    });
    if (!count) add(mix, 'p', 'No enrolled workspaces.');
    const cohorts = add(body, 'div', null, 'metrics');
    metric(
      cohorts,
      'Trial conversion',
      ratio(d.conversion),
      `${d.converted} paid / ${d.trials} starts`,
    );
    metric(
      cohorts,
      'Churn',
      ratio(d.churn),
      d.opening ? `${d.churned} cancelled / ${d.opening} at start` : 'No opening cohort',
    );
    metric(cohorts, 'Active coupons', d.coupons, 'Currently authorized');
    metric(cohorts, 'Open tickets', d.tickets, 'Current owner requests');
    const plans = card(body, 'Current plan mix');
    if (count)
      table(
        plans,
        'Plans',
        ['Plan version', 'Enrolled', 'Active', 'ARR'],
        d.plans.map((r) => [r.plan, r.count, r.active, money(r.arr)]),
      );
    else add(plans, 'p', 'No subscriptions yet.');
    add(
      plans,
      'small',
      'Dates filter invoices, trial starts and cancellations. Recurring values and counts use each workspace’s latest simulated state, not historical balances.',
    );
  }
  function finance() {
    add(body, 'h2', `${d.invoices} invoices · ${d.start} to ${d.end}`);
    if (!d.invoices) {
      add(body, 'p', 'No invoices issued in this period.');
      return;
    }
    const stats = add(body, 'div', null, 'metrics');
    metric(stats, 'Collected', money(t.paid), 'Before deductions');
    metric(stats, 'Settled', money(t.settled), 'Net of clawbacks');
    metric(stats, 'Outstanding', money(t.due), 'Includes overdue');
    metric(stats, 'Overdue', money(t.overdue), 'Past grace deadline');
    const columns = add(body, 'div', null, 'finance-grid');
    const billed = card(columns, 'Invoice breakdown');
    const cash = card(columns, 'Merchant reconciliation');
    for (const [title, key] of [
      ['Plan fees', 'fee'],
      ['Discounts', 'discount'],
      ['Usage', 'usage'],
      ['Invoiced tax', 'tax'],
      ['Billed', 'total'],
      ['Credits', 'credited'],
      ['Outstanding', 'due'],
    ])
      pair(billed, title, money(t[key]));
    for (const [title, key] of [
      ['Collected', 'paid'],
      ['Refunds', 'refunded'],
      ['Chargebacks', 'lost'],
      ['Processing fees', 'fees'],
      ['Dispute holds', 'held'],
      ['Unsettled', 'unsettled'],
      ['Settled', 'settled'],
    ])
      pair(cash, title, money(t[key]));
    const usage = card(columns, 'Billed usage');
    for (const [key, name] of Object.entries(unitNames))
      pair(usage, `${key} · ${name}`, `${d.units[key] ?? 0} · ${money(d.charges[key] ?? 0)}`);
    const costs = card(columns, 'Estimated contribution');
    pair(costs, 'Net revenue', money(t.net_revenue));
    pair(costs, 'Variable usage cost', money(d.cost));
    pair(costs, 'Contribution', money(d.contribution));
    pair(costs, 'Contribution margin', ratio(d.margin));
    add(
      costs,
      'small',
      'Illustrative unit costs only. Excludes overhead, payroll and fixed costs. Not accounting profit.',
    );
    add(
      body,
      'p',
      'Balances reflect all adjustments to invoices issued in the selected period, not the dates funds moved.',
    );
  }
  function directory() {
    const filtersBox = add(body, 'div', null, 'report-range');
    const search = add(add(filtersBox, 'label', 'Workspace'), 'input');
    search.type = 'search';
    search.placeholder = 'Search by name';
    function select(label, options) {
      const field = add(add(filtersBox, 'label', label), 'select');
      add(field, 'option', 'All').value = '';
      for (const [key, name] of options) add(field, 'option', name).value = key;
      return field;
    }
    const plan = select(
      'Current plan',
      d.plans.map((p) => [p.plan, p.plan]),
    );
    const phase = select('Subscription state', Object.entries(labels));
    const results = add(body, 'div');
    function draw() {
      results.replaceChildren();
      const filtered = d.directory.filter(
        (r) =>
          (!plan.value || r.plan === plan.value) &&
          (!phase.value || r.phase === phase.value) &&
          r.name.toLowerCase().includes(search.value.toLowerCase().trim()),
      );
      add(results, 'h2', `${filtered.length} of ${count} subscribers`);
      for (const r of filtered) {
        const box = add(results, 'article');
        const detail = add(box, 'details');
        const title = add(detail, 'summary');
        add(title, 'strong', r.name);
        add(title, 'span', labels[r.phase], 'tag');
        add(title, 'small', `${r.plan} · ${r.cadence} · ${money(r.arr)} ARR`);
        pair(detail, 'Service account', r.status);
        pair(detail, 'Local clock', r.today);
        if (!r.invoices.length) add(detail, 'p', 'No invoices issued in this period.');
        else
          table(
            detail,
            'Workspace invoices',
            ['Issued', 'Cycle', 'Discount', 'Billed', 'Paid', 'Due', 'Settled'],
            r.invoices.map((i) => [
              i.issued,
              i.cycle,
              ...['discount', 'total', 'paid', 'due', 'settled'].map((k) => money(i[k])),
            ]),
          );
      }
    }
    search.oninput = plan.onchange = phase.onchange = draw;
    draw();
  }
  const sections = { Overview: overview, Financials: finance, Subscribers: directory };
  function show(tab) {
    filters.tab = tab;
    body.replaceChildren();
    for (const b of tabs.children) b.removeAttribute('aria-current');
    [...tabs.children].find((b) => b.textContent === tab).setAttribute('aria-current', 'page');
    sections[tab]();
  }
  for (const tab of Object.keys(sections)) button(tabs, tab, () => show(tab));
  show(filters.tab ?? 'Overview');
  const help = add(root, 'details', null, 'method');
  add(help, 'summary', 'How these figures are calculated');
  for (const text of [
    'Each enrolled workspace counts once. Active means a current subscription on an active account. Paid active counts a receipt on that cycle. Grace and trial are separate.',
    'ARR annualizes the current plan fee less its posted discount, including temporary waivers. MRR is ARR divided by 12. Neither is a forecast or cash receipt.',
    'Conversion counts trials started in range with a payment by the end date. Churn counts opening current subscriptions cancelled at least once in range. Empty denominators are unavailable.',
    'Net revenue removes refunds, chargebacks, retained tax and processing fees. Estimated unit costs in paise: AI 1, voice 80, messaging 20, storage 40 and API 0.4. Margin divides contribution by positive net revenue.',
    'Only simulated INR subscription invoices are included. Dates are inclusive. A workspace clock may not yet have reached the end date. Refresh to retrieve a new snapshot.',
  ])
    add(help, 'p', text);
}
