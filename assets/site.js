// Kaulto: menu, index strip, dates, settings from config.js, forms, sharing.
{
  const C = window.KAULTO || {};
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  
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

  // Index strip: tapping the figures shows how often they update
  const idxBtn = document.querySelector('.idx-btn');
  const idxNote = document.getElementById('idx-note');
  if (idxBtn && idxNote) {
    const setNote = open => { idxNote.hidden = !open; idxBtn.setAttribute('aria-expanded', String(open)); };
    idxBtn.addEventListener('click', () => setNote(idxNote.hidden));
    document.addEventListener('click', e => { if (!idxBtn.contains(e.target) && !idxNote.contains(e.target)) setNote(false); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !idxNote.hidden) { setNote(false); idxBtn.focus(); } });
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
  $$('[data-if-email]').forEach(el => { el.hidden = !C.email; });
  $$('[data-email]').forEach(el => {
    if (!C.email) return;
    const a = document.createElement('a');
    a.href = 'mailto:' + C.email;
    a.textContent = C.email;
    el.replaceWith(a);
  });
  $$('[data-checkout]').forEach(a => {
    if (C.researchCheckout) { a.href = C.researchCheckout; a.rel = 'noopener'; }
  });
  $$('[data-manage]').forEach(a => { if (C.researchManage) { a.href = C.researchManage; a.rel = 'noopener'; } });
  $$('[data-if-manage]').forEach(el => { el.hidden = !C.researchManage; });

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

  // Google Analytics. Nothing loads until the visitor accepts; the choice is kept on their device
  // and can be changed from the "Cookie settings" link in the footer.
  const gaId = C.analyticsId;
  if (gaId) {
    const KEY = 'kaulto-analytics';
    const read = () => { try { return localStorage.getItem(KEY); } catch (err) { return null; } };
    const write = v => { try { localStorage.setItem(KEY, v); } catch (err) { /* private mode */ } };
    const privacy = (document.querySelector('.foot a[href*="legal.html"]') || {}).href || 'legal.html';

    // Loads the Google tag exactly as Google Analytics' "Install manually" snippet does.
    // A GTM-… ID is the tag's own container (it already knows where to send data);
    // a G-… ID is a Measurement ID and needs a config call.
    const container = /^GTM-/i.test(gaId);
    let loaded = false;
    const start = () => {
      if (loaded) return;
      loaded = true;
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag('consent', 'default', {
        analytics_storage: 'granted', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied'
      });
      window.gtag('js', new Date());
      if (!container) window.gtag('config', gaId);
      const s = document.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/' + (container ? 'gtm.js' : 'gtag/js') + '?id=' + encodeURIComponent(gaId);
      document.head.append(s);
    };

    // Withdraws consent: removes the Analytics cookies and, if the tag is running, reloads without it.
    const stop = () => {
      if (loaded) window.gtag('consent', 'update', { analytics_storage: 'denied' });
      const names = document.cookie.split(';').map(c => c.split('=')[0].trim()).filter(n => /^_ga/.test(n));
      const host = location.hostname.replace(/^www\./, '');
      names.forEach(n => ['', '; domain=' + host, '; domain=.' + host].forEach(d => {
        document.cookie = `${n}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/${d}`;
      }));
      if (loaded) location.reload();
    };

    const ask = () => {
      if (document.querySelector('.ck')) return;
      const bar = document.createElement('section');
      bar.className = 'ck';
      bar.setAttribute('aria-label', 'Cookies');
      const p = document.createElement('p');
      p.append('Can we use Google Analytics cookies to count visits and see which stories are read? ');
      const more = document.createElement('a');
      more.href = privacy.split('#')[0] + '#privacy';
      more.textContent = 'How it works';
      p.append(more);
      const row = document.createElement('div');
      [['Accept', 'yes'], ['Decline', 'no']].forEach(([label, value]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = label;
        b.addEventListener('click', () => {
          write(value);
          if (value === 'yes') start(); else stop();
          bar.remove();
        });
        row.append(b);
      });
      bar.append(p, row);
      document.body.append(bar);
    };

    const choice = read();
    if (choice === 'yes') start(); else if (choice !== 'no') ask();

    $$('[data-cookies]').forEach(el => {
      el.hidden = false;
      el.addEventListener('click', e => { e.preventDefault(); ask(); });
    });
    $$('[data-analytics]').forEach(el => { el.hidden = false; });
    $$('[data-no-analytics]').forEach(el => { el.hidden = true; });
  }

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
