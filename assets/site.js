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

  // Section tabs: bring the current one into view when the row is wider than the screen
  const tab = document.querySelector('.tabs [aria-current]');
  if (tab) {
    const row = tab.parentElement;
    row.scrollLeft += tab.getBoundingClientRect().left - row.getBoundingClientRect().left - (row.clientWidth - tab.offsetWidth) / 2;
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

  // Animated story pictures: a pause button, shown on hover and keyboard focus (and on touch screens, in the article)
  $$('.ph video').forEach(v => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'pause';
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="bars" d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/><path class="play" d="M8 5l11 7-11 7z"/></svg>';
    let off = false;
    const show = () => {
      b.classList.toggle('off', off);
      b.setAttribute('aria-label', off ? 'Play animation' : 'Pause animation');
    };
    b.addEventListener('click', () => { off = !off; if (off) v.pause(); else v.play().catch(() => {}); show(); });
    show();
    v.after(b);
  });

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

  // Forms are emailed to the address in config.js (signups) by FormSubmit, formsubmit.co
  async function save(type, data) {
    if (!C.signups) throw new Error('Forms are not set up');
    const fields = { page: location.pathname.slice(0, 200), _subject: `Kaulto ${type} sign-up`, _template: 'table', _captcha: 'false' };
    for (const [k, v] of Object.entries(data)) if (v) fields[k] = v.slice(0, 2000);
    const res = await fetch('https://formsubmit.co/ajax/' + C.signups, {
      method: 'POST',
      referrerPolicy: 'origin', // every page sends the same referrer, so the address is activated once for the whole site
      signal: AbortSignal.timeout ? AbortSignal.timeout(30000) : undefined,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(fields)
    });
    const reply = await res.json().catch(() => ({}));
    // Until the address is activated, FormSubmit holds sign-ups and says so; they are kept for when it is.
    const held = /activation/i.test(reply.message || '');
    if (!res.ok || !(String(reply.success) === 'true' || held)) throw new Error('Send failed (' + res.status + ')');
  }

  function done(form) {
    const p = document.createElement('p');
    p.className = 'done';
    p.setAttribute('role', 'status');
    p.tabIndex = -1;
    p.textContent = form.dataset.done || 'Thank you.';
    form.replaceWith(p);
    p.focus({ preventScroll: true });
  }

  $$('form[data-lead]').forEach(form => form.addEventListener('submit', async e => {
    e.preventDefault();
    const status = form.querySelector('.status');
    const button = form.querySelector('[type=submit]');
    const fd = new FormData(form);
    if (fd.get('company')) { done(form); return; } // spam trap
    const data = {};
    for (const [k, v] of fd) if (k !== 'company') data[k] = String(v).trim();
    if ('email' in data && !/@.+\./.test(data.email)) {
      status.textContent = 'Please check your email address.';
      form.querySelector('[name=email]').focus();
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

  // Google Analytics. It runs without a cookie question. Visitors can switch it off, and on again,
  // with the link in the Privacy section of legal.html; the choice is kept on their device.
  const gaId = C.analyticsId;
  if (gaId) {
    const KEY = 'kaulto-analytics';
    const read = () => { try { return localStorage.getItem(KEY); } catch (err) { return null; } };
    const write = v => { try { localStorage.setItem(KEY, v); return true; } catch (err) { return false; } };

    // Opening any page with ?analytics=off switches it off in that browser.
    // Automated checks of the live site do this first, so they aren't counted as visits.
    if (/[?&]analytics=off(&|$)/.test(location.search)) write('no');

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

    const clearCookies = () => {
      const names = document.cookie.split(';').map(c => c.split('=')[0].trim()).filter(n => /^_ga/.test(n));
      const host = location.hostname.replace(/^www\./, '');
      names.forEach(n => ['', '; domain=' + host, '; domain=.' + host].forEach(d => {
        document.cookie = `${n}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/${d}`;
      }));
    };

    // Off for visitors who switched it off, for browsers that send a Global Privacy Control signal
    // and for automated browsers (tests, crawlers, Claude's own checks of the site), unless
    // someone has switched it on in that browser.
    const choice = read();
    const robot = navigator.webdriver === true || /HeadlessChrome|Claude-Agent/.test(navigator.userAgent);
    const quiet = robot || navigator.globalPrivacyControl === true;
    let on = choice === 'yes' || (choice !== 'no' && !quiet);
    if (on) start();

    const links = $$('[data-cookies]');
    const paint = () => links.forEach(el => {
      el.textContent = on ? 'Turn off analytics' : 'Turn on analytics';
    });
    links.forEach(el => {
      el.hidden = false;
      el.addEventListener('click', e => {
        e.preventDefault();
        on = !on;
        const saved = write(on ? 'yes' : 'no');
        if (on) { start(); paint(); return; }
        if (loaded) window.gtag('consent', 'update', { analytics_storage: 'denied' });
        clearCookies();
        // A fresh page is the only way to unload Google's script.
        if (loaded && saved) location.reload(); else paint();
      });
    });
    paint();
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
