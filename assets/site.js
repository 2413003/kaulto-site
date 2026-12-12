// Kaulto: dates, settings from config.js, forms, live prices, sharing.
{
  const C = window.KAULTO || {};
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const root = document.documentElement;
  const isDark = () => root.dataset.theme === 'dark' ||
    (root.dataset.theme !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches);

  // Mobile menu
  const mast = document.querySelector('.mast');
  const burger = document.querySelector('.burger');
  if (mast && burger) {
    const setMenu = open => {
      mast.classList.toggle('open', open);
      burger.setAttribute('aria-expanded', String(open));
      burger.setAttribute('aria-label', open ? 'Close menu' : 'Menu');
    };
    burger.addEventListener('click', () => setMenu(!mast.classList.contains('open')));
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && mast.classList.contains('open')) { setMenu(false); burger.focus(); }
    });
    document.addEventListener('click', e => { if (!mast.contains(e.target)) setMenu(false); });
    matchMedia('(min-width: 900px)').addEventListener('change', e => { if (e.matches) setMenu(false); });
  }

  // Week ahead: drop events that have passed
  const now = new Date();
  const pad = n => String(n).padStart(2, '0');
  const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  $$('[data-date]').forEach(li => { if (li.dataset.date < today) li.remove(); });
  $$('.diary').forEach(s => {
    $$('li', s).slice(4).forEach(li => li.remove());
    if (!s.querySelector('li')) s.remove();
  });

  // Links and text that come from config.js
  $$('[data-portal]').forEach(a => { if (C.portal) { a.href = C.portal; a.hidden = false; } });
  $$('[data-if-email]').forEach(el => { el.hidden = !C.email; });
  $$('[data-email]').forEach(el => {
    if (!C.email) return;
    const a = document.createElement('a');
    a.href = 'mailto:' + C.email;
    a.textContent = C.email;
    el.replaceWith(a);
  });
  $$('[data-checkout]').forEach(a => {
    if (C.signalsCheckout) { a.href = C.signalsCheckout; a.rel = 'noopener'; }
    else if (a.dataset.checkout) { a.textContent = a.dataset.checkout; }
  });
  $$('[data-waitlist]').forEach(el => { el.hidden = Boolean(C.signalsCheckout); });

  // Forms save to Firestore (collection "leads") through its REST API
  async function save(type, data) {
    const f = C.firebase || {};
    if (!f.projectId || !f.apiKey) throw new Error('Forms are not set up');
    const db = `projects/${f.projectId}/databases/(default)/documents`;
    const id = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/[^a-z0-9]/gi, '');
    const fields = { type: { stringValue: type }, page: { stringValue: location.pathname.slice(0, 200) } };
    for (const [k, v] of Object.entries(data)) if (v) fields[k] = { stringValue: v.slice(0, 2000) };
    const res = await fetch(`https://firestore.googleapis.com/v1/${db}:commit?key=${encodeURIComponent(f.apiKey)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ writes: [{
        update: { name: `${db}/leads/${id}`, fields },
        updateTransforms: [{ fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME' }],
        currentDocument: { exists: false }
      }] })
    });
    if (!res.ok) throw new Error('Save failed (' + res.status + ')');
  }

  function done(form) {
    const p = document.createElement('p');
    p.className = 'done';
    p.setAttribute('role', 'status');
    p.textContent = form.dataset.done || 'Thank you.';
    form.replaceWith(p);
  }

  $$('form[data-lead]').forEach(form => form.addEventListener('submit', async e => {
    e.preventDefault();
    const status = form.querySelector('.status');
    const button = form.querySelector('[type=submit]');
    const fd = new FormData(form);
    if (fd.get('company')) { done(form); return; } // spam trap
    const data = {};
    for (const [k, v] of fd) if (k !== 'company') data[k] = String(v).trim();
    if (form.dataset.lead === 'fund' && data.criteria === 'neither') {
      status.textContent = 'The Kaulto Fund is only open to investors who meet one of these tests. Kaulto Signals may suit you instead.';
      return;
    }
    button.disabled = true;
    status.textContent = 'Sending…';
    try {
      await save(form.dataset.lead, data);
      done(form);
    } catch (err) {
      status.textContent = C.email
        ? `Sorry, that didn't send. Please email ${C.email}.`
        : "Sorry, that didn't send. Please try again shortly.";
      button.disabled = false;
    }
  }));

  // Live prices from TradingView
  const TV = {
    tape: ['ticker-tape', {
      symbols: [
        { proName: 'FOREXCOM:SPXUSD', title: 'S&P 500' },
        { proName: 'FOREXCOM:NSXUSD', title: 'Nasdaq 100' },
        { proName: 'FOREXCOM:DJI', title: 'Dow' },
        { proName: 'FOREXCOM:UKXGBP', title: 'FTSE 100' },
        { proName: 'FX_IDC:GBPUSD', title: 'GBP/USD' },
        { proName: 'TVC:US10Y', title: 'US 10Y' },
        { proName: 'TVC:UKOIL', title: 'Brent' },
        { proName: 'OANDA:XAUUSD', title: 'Gold' }
      ],
      showSymbolLogo: false, isTransparent: true, displayMode: 'adaptive', locale: 'en'
    }],
    overview: ['market-overview', {
      dateRange: '1D', showChart: true, locale: 'en', width: '100%', height: '100%',
      isTransparent: true, showSymbolLogo: false, showFloatingTooltip: false,
      tabs: [
        { title: 'Indices', symbols: [
          { s: 'FOREXCOM:SPXUSD', d: 'S&P 500' }, { s: 'FOREXCOM:NSXUSD', d: 'Nasdaq 100' },
          { s: 'FOREXCOM:DJI', d: 'Dow 30' }, { s: 'FOREXCOM:UKXGBP', d: 'FTSE 100' }] },
        { title: 'Rates & FX', symbols: [
          { s: 'TVC:US10Y', d: 'US 10-year yield' }, { s: 'TVC:GB10Y', d: 'UK 10-year yield' },
          { s: 'FX_IDC:GBPUSD', d: 'GBP/USD' }, { s: 'FX_IDC:EURUSD', d: 'EUR/USD' }] },
        { title: 'Commodities', symbols: [
          { s: 'TVC:UKOIL', d: 'Brent crude' }, { s: 'OANDA:XAUUSD', d: 'Gold' },
          { s: 'BITSTAMP:BTCUSD', d: 'Bitcoin' }] }
      ]
    }]
  };
  $$('[data-tv]').forEach(el => {
    const spec = TV[el.dataset.tv];
    if (!spec) return;
    const [kind, cfg] = spec;
    el.classList.add('tradingview-widget-container');
    el.innerHTML = '<div class="tradingview-widget-container__widget"></div>';
    const s = document.createElement('script');
    s.src = `https://s3.tradingview.com/external-embedding/embed-widget-${kind}.js`;
    s.async = true;
    s.textContent = JSON.stringify({ ...cfg, colorTheme: isDark() ? 'dark' : 'light' });
    s.onerror = () => { el.dataset.failed = ''; };
    el.appendChild(s);
    setTimeout(() => { if (!el.querySelector('iframe')) el.dataset.failed = ''; }, 8000);
  });

  // Copy article link
  $$('[data-copy]').forEach(b => b.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(location.href.split('#')[0]);
      b.textContent = 'Link copied';
    } catch (err) {
      b.textContent = 'Copy failed';
    }
  }));

  // Hide photos that fail to load, leaving their caption
  $$('.ph img').forEach(img => {
    const hide = () => img.closest('.ph').classList.add('noimg');
    if (img.complete && !img.naturalWidth) hide(); else img.addEventListener('error', hide);
  });
}
