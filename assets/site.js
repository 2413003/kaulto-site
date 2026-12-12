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
    if (C.researchCheckout) { a.href = C.researchCheckout; a.rel = 'noopener'; }
    else if (a.dataset.checkout) { a.textContent = a.dataset.checkout; }
  });
  $$('[data-waitlist]').forEach(el => { el.hidden = Boolean(C.researchCheckout); });
  $$('[data-if-checkout]').forEach(el => { el.hidden = !C.researchCheckout; });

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
      status.textContent = 'The Kaulto Fund is only open to investors who meet one of these tests. Kaulto Research may suit you instead.';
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
