// Day/night edition switch. Runs in <head> so the stored edition is set before first paint.
(function () {
  var root = document.documentElement;
  var stored = null;
  try { stored = localStorage.getItem('edition'); } catch (e) {}
  // A chosen edition overrides the media-query pair of theme-color metas (the no-JS default).
  var setEdition = function (edition) {
    root.dataset.edition = edition;
    var metas = document.querySelectorAll('meta[name="theme-color"][data-edition]');
    for (var i = 0; i < metas.length; i++) {
      metas[i].media = metas[i].dataset.edition === edition ? 'all' : 'not all';
    }
  };
  if (stored === 'day' || stored === 'night') setEdition(stored);

  document.addEventListener('DOMContentLoaded', function () {
    var button = document.querySelector('.edition-toggle');
    if (!button) return;
    var dark = window.matchMedia('(prefers-color-scheme: dark)');
    var current = function () { return root.dataset.edition || (dark.matches ? 'night' : 'day'); };
    var sync = function () { button.setAttribute('aria-pressed', current() === 'night' ? 'true' : 'false'); };
    if (dark.addEventListener) dark.addEventListener('change', sync);
    button.hidden = false;
    sync();
    button.addEventListener('click', function () {
      var next = current() === 'night' ? 'day' : 'night';
      setEdition(next);
      sync();
      try { localStorage.setItem('edition', next); } catch (e) {}
    });
  });
})();
