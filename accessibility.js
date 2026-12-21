/* Keep keyboard focus inside the visible dialog and restore it on close. */
(() => {
  const guide = document.getElementById('kpssGuideBanner');
  const updateGuide = () => {
    if (guide) guide.style.display = Date.now() >= Date.parse('2026-12-17T00:00:00+03:00') && Date.now() <= Date.parse('2026-12-24T23:59:59+03:00') ? '' : 'none';
  };
  updateGuide();
  if (guide) setInterval(updateGuide, 60000);
  const ids = ['onboardingModal','qualFinderModal','qualCodeModal','legalModal','a11yModal','importModal','notifModal','employerModal'];
  const dialogs = ids.map(id => document.getElementById(id)).filter(Boolean);
  const selector = 'a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
  let current = null;
  const previous = new WeakMap();
  const visible = el => !!(el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
  const controls = el => [...el.querySelectorAll(selector)].filter(visible);
  const opened = el => !el.classList.contains('hidden') && getComputedStyle(el).display !== 'none';
  function sync() {
    const next = dialogs.filter(opened).at(-1) || null;
    if (next === current) return;
    const old = current;
    current = next;
    if (next) {
      previous.set(next, document.activeElement);
      next.setAttribute('tabindex','-1');
      (controls(next)[0] || next).focus({preventScroll:true});
    } else if (old) {
      const trigger = previous.get(old);
      if (trigger && trigger.isConnected && visible(trigger)) trigger.focus({preventScroll:true});
    }
  }
  const observer = new MutationObserver(sync);
  dialogs.forEach(d => observer.observe(d,{attributes:true,attributeFilter:['class','style','hidden']}));
  document.addEventListener('keydown', e => {
    if (!current || e.key !== 'Tab') return;
    const list = controls(current);
    if (!list.length) { e.preventDefault(); current.focus(); return; }
    const at = list.indexOf(document.activeElement);
    if (e.shiftKey && at <= 0) { e.preventDefault(); list.at(-1).focus(); }
    else if (!e.shiftKey && (at < 0 || at === list.length-1)) { e.preventDefault(); list[0].focus(); }
  }, true);
  document.addEventListener('focusin', e => {
    if (current && !current.contains(e.target)) (controls(current)[0] || current).focus({preventScroll:true});
  });
  sync();
})();
