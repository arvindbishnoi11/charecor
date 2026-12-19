/**
 * preview/boot-errors.js — earliest error hook (external classic script).
 *
 * Runs before the ES module graph, so ANY failure — a 404 on a module, an
 * unresolvable import specifier, a thrown error during evaluation — becomes
 * a visible red toast instead of an eternal loading spinner.
 */
(function () {
  function show(msg) {
    // benign browser notice, not an app failure — never alarm the user with it
    if (msg && msg.indexOf('ResizeObserver loop') !== -1) return;
    try {
      var el = document.getElementById('errtoast');
      if (!el) {
        el = document.createElement('div');
        el.id = 'errtoast';
        document.body.appendChild(el);
      }
      el.textContent = '\u26a0 ' + msg;
      el.classList.remove('hidden');
      var ld = document.getElementById('loading');
      if (ld) {
        ld.classList.add('done');
        setTimeout(function () { if (ld.parentNode) ld.parentNode.removeChild(ld); }, 400);
      }
    } catch (e) { /* never let the reporter itself throw */ }
  }

  // capture phase: catches resource load failures (script/link/img) too
  window.addEventListener('error', function (e) {
    var t = e.target;
    if (t && t !== window && t.src) { show('failed to load: ' + t.src); return; }
    if (t && t !== window && t.href) { show('failed to load: ' + t.href); return; }
    show((e.error && e.error.message) || e.message || 'unknown script error');
  }, true);

  window.addEventListener('unhandledrejection', function (e) {
    var r = e.reason;
    show((r && (r.message || String(r))) || 'unhandled promise rejection');
  });

  window.__fatal = show;
})();
