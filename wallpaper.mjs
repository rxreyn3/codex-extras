import fs from 'node:fs';
import path from 'node:path';

// Read only the managed Ghostty entry. Never pass a path or arbitrary CSS to the page.
function ghosttyImage(file) {
  const match = fs.readFileSync(file, 'utf8').match(/^background-image\s*=\s*(".*")\s*$/m);
  if (!match) throw new Error('incomplete wallpaper entry');
  return JSON.parse(match[1]);
}

export function readWallpaper(file) {
  return readImage(ghosttyImage(file));
}

function readImage(image) {
  const type = new Map([['.jpg', 'jpeg'], ['.jpeg', 'jpeg'], ['.png', 'png'], ['.webp', 'webp']])
    .get(path.extname(image).toLowerCase());
  if (!type || !path.isAbsolute(image)) throw new Error('unsupported wallpaper');
  return 'data:image/' + type + ';base64,' + fs.readFileSync(image, 'base64');
}

// Match the embedded Dot conversation, not floating chats, previews or right panels.
const dotRoot = '#root :is([data-app-shell-main-pane], [data-app-shell-page-surface]) ' +
  '.messaging-root.messaging-embedded:not([data-floating]:not([data-floating="false"]), [inert], [inert] *, [aria-hidden="true"], [aria-hidden="true"] *, aside *)';

// Bind the update to this specific document. A navigation invalidates the handle.
async function mainDocument(dotRoot) {
  if (window !== window.top || location.protocol !== 'app:' || location.host !== '-' ||
      location.pathname !== '/index.html') return null;
  // The main pane mounts after the desktop shell has loaded.
  for (let i = 0; i < 100; i++) {
    if (document.querySelector('#root [data-app-shell-main-surface] [data-app-shell-main-pane], ' + dotRoot)) return document;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  return null;
}

async function paint(url, dotRoot) {
  if (!url) {
    this.getElementById('codex-ghostty-wallpaper')?.remove();
    return true;
  }
  const image = new Image();
  image.src = url;
  await image.decode();
  let style = this.getElementById('codex-ghostty-wallpaper');
  if (!style) {
    style = this.createElement('style');
    style.id = 'codex-ghostty-wallpaper';
    this.head.append(style);
  }
  // The workspace already has a solid ::before behind both panes. Paint
  // immediately above it, without resizing the image when the divider moves.
  const workspace = '[data-app-shell-main-surface] > div:has(> [data-app-shell-main-pane])';
  const dockedDot = `${dotRoot}:is(${workspace} *)`;
  const standaloneDot = `${dotRoot}:not(${workspace} *)`;
  // Size the image to cover the window. Anchor the sidebar to the left edge
  // and the workspace to the right, with the same crop on both sides.
  const width = `max(100vw, ${100 * image.naturalWidth / image.naturalHeight}vh)`;
  const crop = `calc((100vw - ${width}) / 2)`;
  style.textContent = `
    @media screen {
      #app-shell-sidebar::after,
      ${workspace}::after,
      ${standaloneDot}::after {
        content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;
        background: right ${crop} center / ${width} auto no-repeat url("${url}");
        opacity: 0.18;
      }
      #app-shell-sidebar::after {
        background-position: left ${crop} center;
        opacity: 0.1;
      }
      /* Dot has its own solid messaging root and thread pane. Reveal the
         existing workspace layer, or paint one on a standalone Dot page. */
      ${dockedDot},
      ${dotRoot} > .thread-pane,
      ${dotRoot} > .workspace > .thread-pane {
        background-color: transparent !important;
      }
      ${standaloneDot} { isolation: isolate; }
      ${standaloneDot}::after {
        background-attachment: fixed;
        background-position: center;
      }
      ${workspace} aside[data-app-shell-focus-area="right-panel"]:has([data-thread-find-target="conversation"], .codex-extras-quick-chat),
      ${workspace} aside[data-app-shell-focus-area="right-panel"] div:has([data-thread-find-target="conversation"], .codex-extras-quick-chat) {
        background-color: transparent !important;
      }
    }`;
  const pane = this.querySelector(workspace) ?? this.querySelector(standaloneDot);
  return !!pane && getComputedStyle(pane, '::after').backgroundImage.startsWith('url(');
}

export function followWallpaper(file, send, log, folder) {
  const pages = new Set();
  let current = null, selected, signature;
  async function apply(session) {

    const doc = await send('Runtime.evaluate', { expression: '(' + mainDocument + ')(' + JSON.stringify(dotRoot) + ')', awaitPromise: true }, session);
    const objectId = doc.result?.result?.objectId;
    if (!objectId || !pages.has(session)) return;
    const result = await send('Runtime.callFunctionOn', {
      objectId, functionDeclaration: paint.toString(), arguments: [{ value: current }, { value: dotRoot }], awaitPromise: true,
    }, session);
    send('Runtime.releaseObject', { objectId }, session);
    if (result.result?.result?.value !== true) log('Wallpaper update failed');
    else log('Wallpaper applied');
  }
  function choose(advance) {
    if (folder && fs.existsSync(folder)) {
      if (fs.existsSync(path.join(folder, 'off.txt'))) return;
      const names = fs.readdirSync(folder, { withFileTypes: true })
        .filter(entry => entry.isFile() && !entry.name.startsWith('.') && /\.(jpe?g|png|webp)$/i.test(entry.name))
        .map(entry => path.join(folder, entry.name)).sort();
      if (names.length) {
        const index = names.indexOf(selected);
        return names[index < 0 ? 0 : (index + Number(advance)) % names.length];
      }
    }
    if (file && fs.existsSync(file)) return ghosttyImage(file);
  }

  async function refresh(advance = false) {
    try {
      const next = choose(advance);
      const stat = next && fs.statSync(next);
      const key = stat && [stat.ino, stat.size, stat.mtimeMs].join('/');
      if (next === selected && signature === key) return;
      current = next ? readImage(next) : null;
      selected = next;
      signature = key;
      await Promise.all([...pages].map(apply));
    } catch (error) {
      log('Wallpaper unavailable', error.code ?? 'invalid entry');
    }
  }
  const rotate = () => refresh(true);
  const changed = () => refresh();
  refresh();
  const sources = [file, folder].filter(Boolean);
  for (const source of sources) fs.watchFile(source, { interval: 1000, persistent: false }, changed);
  const timer = folder && setInterval(rotate, 30 * 60 * 1000).unref();
  return {
    ready(session) { pages.add(session); if (current) return apply(session); },
    detach(session) { pages.delete(session); },
    refresh, rotate,
    stop() {
      clearInterval(timer);
      for (const source of sources) fs.unwatchFile(source, changed);
      pages.clear();
    },
  };
}
