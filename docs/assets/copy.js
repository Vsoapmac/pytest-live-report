(() => {
  const chinese = document.documentElement.lang.startsWith('zh');
  const [copy, copied, failed] = chinese
    ? ['复制代码', '已复制', '复制失败，请手动复制']
    : ['Copy code', 'Copied', 'Copy failed. Please copy manually.'];

  for (const code of document.querySelectorAll('.content pre > code')) {
    const pre = code.parentElement;
    // Kramdown/Rouge wraps highlighted blocks; Marked uses a bare <pre>.
    const source = pre.closest('.highlighter-rouge, figure.highlight') || pre;
    const block = document.createElement('div');
    const toolbar = document.createElement('div');
    const status = document.createElement('span');
    const button = document.createElement('button');

    block.className = 'code-block';
    toolbar.className = 'code-toolbar';
    status.className = 'code-copy-status';
    status.setAttribute('role', 'status');
    button.className = 'code-copy';
    button.type = 'button';
    button.dataset.codeCopy = '';
    button.textContent = copy;
    toolbar.append(status, button);
    source.before(block);
    block.append(toolbar, source);

    let timer;
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      status.textContent = '';
      try {
        await navigator.clipboard.writeText(code.textContent);
        status.textContent = copied;
      } catch {
        status.textContent = failed;
      }
      timer = setTimeout(() => { status.textContent = ''; }, 2500);
    });
  }
})();
