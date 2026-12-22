import fs from 'node:fs';
import path from 'node:path';

// Read only the managed Ghostty entry. Never pass a path or arbitrary CSS to the page.
export function readWallpaper(file) {
  const match = fs.readFileSync(file, 'utf8').match(/^background-image\s*=\s*(".*")\s*$/m);
  if (!match) throw new Error('incomplete wallpaper entry');
  const image = JSON.parse(match[1]);
  const type = new Map([['.jpg', 'jpeg'], ['.jpeg', 'jpeg'], ['.png', 'png'], ['.webp', 'webp']])
    .get(path.extname(image).toLowerCase());
  if (!type || !path.isAbsolute(image)) throw new Error('unsupported wallpaper');
  return 'data:image/' + type + ';base64,' + fs.readFileSync(image, 'base64');
}

// Bind the update to this specific document. A navigation invalidates the handle.
async function mainDocument() {
  if (window !== window.top || location.protocol !== 'app:' || location.host !== '-' ||
      location.pathname !== '/index.html') return null;
  // The main pane mounts after the desktop shell has loaded.
  for (let i = 0; i < 100; i++) {
    if (document.querySelector('#root [data-app-shell-main-surface] [data-app-shell-main-pane]')) return document;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  return null;
}

async function paint(url) {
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
  // Size the image to cover the window. Anchor the sidebar to the left edge
  // and the workspace to the right, with the same crop on both sides.
  const width = `max(100vw, ${100 * image.naturalWidth / image.naturalHeight}vh)`;
  const crop = `calc((100vw - ${width}) / 2)`;
  style.textContent = `
    @media screen {
      #app-shell-sidebar::after,
      ${workspace}::after {
        content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;
        background: right ${crop} center / ${width} auto no-repeat url("${url}");
        opacity: 0.18;
      }
      #app-shell-sidebar::after {
        background-position: left ${crop} center;
        opacity: 0.1;
      }
      ${workspace} aside[data-app-shell-focus-area="right-panel"]:has([data-thread-find-target="conversation"]),
      ${workspace} aside[data-app-shell-focus-area="right-panel"] div:has([data-thread-find-target="conversation"]) {
        background-color: transparent !important;
      }
    }`;
  const pane = this.querySelector(workspace);
  return !!pane && getComputedStyle(pane, '::after').backgroundImage.startsWith('url(');
}

export function followWallpaper(file, send, log) {
  const pages = new Set();
  let current;
  async function apply(session) {
    if (!current) return;
    const doc = await send('Runtime.evaluate', { expression: '(' + mainDocument + ')()', awaitPromise: true }, session);
    const objectId = doc.result?.result?.objectId;
    if (!objectId || !pages.has(session)) return;
    const result = await send('Runtime.callFunctionOn', {
      objectId, functionDeclaration: paint.toString(), arguments: [{ value: current }], awaitPromise: true,
    }, session);
    send('Runtime.releaseObject', { objectId }, session);
    if (result.result?.result?.value !== true) log('Wallpaper update failed');
    else log('Wallpaper applied');
  }
  function refresh() {
    try { current = readWallpaper(file); }
    catch (error) { log('Wallpaper unavailable', error.code ?? 'invalid entry'); return; }
    for (const session of pages) apply(session);
  }
  refresh();
  fs.watchFile(file, { interval: 1000, persistent: false }, refresh);
  return {
    ready(session) { pages.add(session); return apply(session); },
    detach(session) { pages.delete(session); },
  };
}
