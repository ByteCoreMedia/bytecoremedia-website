(() => {
  const dialog = document.getElementById('teaser-dialog');
  const player = document.getElementById('film-player');
  const close = document.getElementById('close-film');
  if (!dialog || !player || !close || typeof dialog.showModal !== 'function') return;

  let trigger;
  for (const link of document.querySelectorAll('[data-watch]')) {
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      trigger = link;
      dialog.showModal();
      player.play().catch(() => {
        // Native controls remain available when the browser requires a second activation.
      });
    });
  }
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    player.pause();
    trigger?.focus();
  });
  window.addEventListener('pagehide', () => player.pause());
})();
