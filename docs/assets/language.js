(() => {
  const link = document.querySelector('[data-language-switch]');
  if (!link) return;

  const destination = new URL(link.href);
  function syncSection() {
    const hash = window.location.hash;
    destination.hash = hash && document.getElementById(hash.slice(1)) ? hash : '';
    link.href = destination.href;
  }

  syncSection();
  window.addEventListener('hashchange', syncSection);
})();
