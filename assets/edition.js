'use strict';
(() => {
  const head = document.querySelector('.masthead');
  const trigger = head.querySelector('.menu-trigger');
  const links = head.querySelector('.primary-navigation');
  const compact = matchMedia('(max-width: 960px)');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function menu(show, restore = false) {
    trigger.setAttribute('aria-expanded', String(show));
    head.classList.toggle('menu-visible', show);
    if (show) {
      head.classList.remove('masthead--hidden');
    } else {
      links.querySelectorAll('details[open]').forEach(item => item.open = false);
      if (restore && compact.matches) trigger.focus({preventScroll: true});
    }
  }
  trigger.hidden = false;
  trigger.addEventListener('click', () => menu(!head.classList.contains('menu-visible')));
  compact.addEventListener('change', () => menu(false));
  function outside(event) {
    if (head.classList.contains('menu-visible') &&
        !links.contains(event.target) && !trigger.contains(event.target)) menu(false);
  }
  document.addEventListener('pointerdown', outside);
  document.addEventListener('focusin', outside);
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || !head.classList.contains('menu-visible')) return;
    if (links.querySelector('details[open]')) return;
    event.preventDefault();
    menu(false, true);
  }, {capture: true});
  window.addEventListener('pagehide', () => menu(false));

  // Keep the current section when switching between translated pages.
  const language = head.querySelector('.lang-toggle');
  if (language) {
    const dest = new URL(language.href);
    function sameSection() {
      const id = location.hash.slice(1);
      dest.hash = id && document.getElementById(id) ? id : '';
      language.href = dest.href;
    }
    window.addEventListener('hashchange',sameSection);
    sameSection();
  }

  // A keyboard equivalent for the search button. Never hijack typing inside a control.
  const search = head.querySelector('[data-site-search-open]');
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.repeat || event.isComposing || event.altKey ||
        event.metaKey || event.ctrlKey || event.key !== '/' ||
        event.target.closest('input,textarea,select,[contenteditable]') ||
        document.querySelector('dialog[open]') || !search || search.hidden) return;
    event.preventDefault();
    menu(false);
    search.click();
  });
  if (search) search.setAttribute('aria-keyshortcuts', '/');

  // Offset the two cubic curves of every strand. The shared tangent keeps
  // the fold smooth while the crest travels across the width and depth.
  const signature = document.querySelector('.frontispiece .signature');
  if (signature) {
    const paths = [...signature.querySelectorAll('.fold path')];
    const strands = paths.map((path, i) => {
      const still = path.getAttribute('d');
      const points = still.match(/-?\d+(?:\.\d+)?/g).map(Number);
      return {path, still, points, depth: i / (paths.length - 1)};
    });
    let elapsed = 0, last = null, frame = null;
    let visible = !('IntersectionObserver' in window);

    function draw(now) {
      if (last !== null) elapsed += Math.min(now - last, 64);
      last = now;
      const phase = elapsed * (2 * Math.PI / 10400);
      const amount = Math.sin(Math.min(1, elapsed / 900) * Math.PI / 2);
      for (const {path, points: p, depth} of strands) {
        const t = phase - 1.65 * depth;
        const shift = amount * (35 * Math.sin(t - 1.7) + 11 * Math.sin(2 * phase + depth));
        const lift = amount * (52 * Math.sin(t - 2.8) + 14 * Math.sin(2 * phase - 3.6 + depth));
        const tilt = amount * (69 * Math.cos(t - 2.8) + 13 * Math.cos(2 * phase - 3.6 + depth));
        const spread = amount * 16 * Math.cos(phase + depth * 1.8);
        const point = (i, dx, dy) => (p[i] + dx).toFixed(2) + ' ' + (p[i+1] + dy).toFixed(2);
        path.setAttribute('d',
          'M' + point(0, 0, amount * 19 * Math.sin(t)) +
          'C' + point(2, amount * 22 * Math.cos(t), amount * 64 * Math.sin(t - .55)) +
          ' ' + point(4, shift - spread, lift + tilt) +
          ' ' + point(6, shift, lift) +
          'C' + point(8, shift + spread, lift - tilt) +
          ' ' + point(10, amount * 36 * Math.cos(t - 4.8), amount * 69 * Math.sin(t - 5.1)) +
          ' ' + point(12, 0, amount * 24 * Math.sin(t - 5.95)));
      }
      frame = requestAnimationFrame(draw);
    }
    function stop() {
      if (frame !== null) cancelAnimationFrame(frame);
      last = frame = null;
    }
    function sync() {
      if (!visible || reduced.matches || document.hidden) stop();
      else if (frame === null) frame = requestAnimationFrame(draw);
    }
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(entries => {
        visible = entries[entries.length - 1].isIntersecting;
        sync();
      }).observe(signature);
    }
    reduced.addEventListener('change', () => {
      if (reduced.matches) {
        elapsed = 0;
        for (const {path, still} of strands) path.setAttribute('d', still);
      }
      sync();
    });
    document.addEventListener('visibilitychange', sync);
    window.addEventListener('pagehide', stop);
    window.addEventListener('pageshow', sync);
    sync();
  }

  if (document.body.hasAttribute('data-article')) {
    const progress = document.createElement('div');
    progress.className = 'reading-progress';
    progress.setAttribute('aria-hidden','true');
    document.body.append(progress);
    const article = document.querySelector('article.prose');
    let queued = false;
    function paint() {
      queued = false;
      const end = article ? article.getBoundingClientRect().bottom + scrollY : document.body.scrollHeight;
      const amount = Math.min(1, Math.max(0, scrollY / Math.max(1,end-innerHeight)));
      progress.style.transform = 'scaleX(' + amount + ')';
      progress.hidden = end <= innerHeight || reduced.matches;
    }
    function update() {
      if (!queued) {queued = true; requestAnimationFrame(paint);}
    }
    window.addEventListener('scroll', update, {passive:true});
    window.addEventListener('resize', update);
    reduced.addEventListener('change', update);
    if (article && 'ResizeObserver' in window) new ResizeObserver(update).observe(article);
    update();
  }

  const library = document.querySelector('.research-library');
  const mode = document.querySelector('.view-switch');
  if (mode && library && library.querySelector('.research-grid')) {
    const storageKey = 'ri-insights-layout';
    const buttons = [...mode.querySelectorAll('[data-layout]')];
    function setLayout(layout) {
      library.dataset.layout = layout;
      buttons.forEach(button => button.setAttribute('aria-pressed', String(layout === button.dataset.layout)));
    }
    let initial = 'grid';
    try { if (localStorage.getItem(storageKey) === 'list') initial = 'list'; } catch {}
    setLayout(initial);
    buttons.forEach(button => button.addEventListener('click', () => {
      const layout = button.dataset.layout;
      if (library.dataset.layout === layout) return;
      setLayout(layout);
      if (!reduced.matches && library.animate) {
        library.animate([{opacity:.62, transform:'translateY(5px)'}, {opacity:1,transform:'none'}],
          {duration:240,easing:'cubic-bezier(.22,.75,.24,1)'});
      }
      try {localStorage.setItem(storageKey, layout);} catch {}
    }));
    mode.hidden = false;
  }
})();
