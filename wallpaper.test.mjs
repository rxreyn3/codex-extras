import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { followWallpaper } from './wallpaper.mjs';

test('only the desktop main pane gets wallpaper updates, including after a rewrite', async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wallpaper-'));
  const config = path.join(dir, 'wallpaper.conf');
  t.after(() => {
    fs.unwatchFile(config);
    fs.rmSync(dir, { recursive: true });
  });
  const select = name => {
    const file = path.join(dir, name);
    fs.writeFileSync(file, name);
    fs.writeFileSync(config, 'background-image = ' + JSON.stringify(file));
  };
  select('first.jpg');
  const sent = [];
  const send = async (method, params, session) => {
    if (method === 'Runtime.evaluate') {
      const window = {};
      window.top = window;
      const location = new URL(session);
      const document = { querySelector: () => true };
      const doc = await vm.runInNewContext(params.expression, { window, location, document });
      return { result: { result: doc ? { objectId: session } : {} } };
    }
    if (method === 'Runtime.callFunctionOn') sent.push([session, params.arguments[0].value]);
    return { result: { result: { value: true } } };
  };
  const wallpaper = followWallpaper(config, send, () => {});
  const main = 'app://-/index.html?restoreLastRoute=true';
  await wallpaper.ready('https://example.org/index.html');
  await wallpaper.ready('app://-/other.html');
  await wallpaper.ready(main);
  assert.deepEqual(sent, [[main, 'data:image/jpeg;base64,' + Buffer.from('first.jpg').toString('base64')]]);
  select('second.png');
  for (let i = 0; sent.length === 1 && i < 40; i++) await new Promise(resolve => setTimeout(resolve, 100));
  assert.deepEqual(sent.slice(1), [[main, 'data:image/png;base64,' + Buffer.from('second.png').toString('base64')]]);
});

test('a direct Dot route can receive, rotate and remove the shared wallpaper', async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'dot-wallpaper-'));
  const styles = new Map();
  let dotSelector;
  const dot = {};
  const document = {
    querySelector(selector) {
      // The standalone Dot page has no standard main pane.
      return selector.includes('.messaging-root.messaging-embedded') ? dot : null;
    },
    getElementById: id => styles.get(id),
    createElement: () => ({ remove() { styles.delete(this.id); } }),
    head: { append: style => styles.set(style.id, style) },
  };
  class Image { async decode() { this.naturalWidth = 2; this.naturalHeight = 1; } }
  const window = {};
  window.top = window;
  const context = { window, location: new URL('app://-/index.html'), document, Image,
    getComputedStyle: () => ({ backgroundImage: 'url(wallpaper)' }) };
  const logs = [];
  const watcher = followWallpaper(undefined, async (method, params) => {
    if (method === 'Runtime.evaluate') {
      const doc = await vm.runInNewContext(params.expression, context);
      return { result: { result: doc === document ? { objectId: 'dot' } : {} } };
    }
    if (method === 'Runtime.callFunctionOn') {
      dotSelector = params.arguments[1].value;
      const paint = vm.runInNewContext('(' + params.functionDeclaration + ')', context);
      return { result: { result: { value: await paint.call(document, ...params.arguments.map(arg => arg.value)) } } };
    }
    return {};
  }, message => logs.push(message), dir);
  t.after(() => { watcher.stop(); fs.rmSync(dir, { recursive: true }); });
  fs.writeFileSync(path.join(dir, 'a.png'), 'first');
  fs.writeFileSync(path.join(dir, 'b.png'), 'second');
  await watcher.refresh();
  await watcher.ready('dot');
  const css = () => styles.get('codex-ghostty-wallpaper').textContent;
  assert.match(dotSelector, /\[data-app-shell-main-pane\].*\[data-app-shell-page-surface\]/);
  assert.match(dotSelector, /aside \*/);
  assert.match(dotSelector, /\[inert\]/);
  assert.ok(css().includes(`${dotSelector} > .thread-pane`));
  assert.match(css(), /background-color: transparent !important/);
  assert.match(css(), /background-attachment: fixed/);
  assert.ok(css().includes(Buffer.from('first').toString('base64')));
  assert.equal(logs.at(-1), 'Wallpaper applied');
  await watcher.rotate();
  assert.ok(css().includes(Buffer.from('second').toString('base64')));
  fs.writeFileSync(path.join(dir, 'off.txt'), '');
  await watcher.refresh();
  assert.equal(styles.size, 0);
});

// Run with CHROME_BIN pointing to a Chromium executable. No desktop profile needed.
test('one stationary wallpaper spans the split without clearing controls or other tabs',
  { skip: !process.env.CHROME_BIN }, async t => {
    const { execFileSync } = await import('node:child_process');
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'split-chat-'));
    const config = path.join(dir, 'wallpaper.conf');
    t.after(() => {
      fs.unwatchFile(config);
      fs.rmSync(dir, { recursive: true, force: true });
    });
    fs.writeFileSync(config, 'background-image = ' + JSON.stringify(path.join(dir, 'test.png')));
    fs.writeFileSync(path.join(dir, 'test.png'), 'fixture');
    let paint, dotSelector;
    const wallpaper = followWallpaper(config, async (method, params) => {
      if (method === 'Runtime.callFunctionOn') {
        paint = params.functionDeclaration;
        dotSelector = params.arguments[1].value;
      }
      return { result: { result: { objectId: 'document', value: true } } };
    }, () => {});
    await wallpaper.ready('fixture');
    const html = path.join(dir, 'test.html');
    fs.writeFileSync(html, `<!doctype html><style>
      body { margin:0 } #root { display:flex }
      #app-shell-sidebar { position:relative; isolation:isolate; flex:1 }
      main { width:600px }
      #workspace { position:relative; isolation:isolate; display:flex; width:100%; height:300px }
      #workspace::before { content:""; position:absolute; inset:0; z-index:-1; background:black }
      [data-app-shell-main-pane] { flex:1 }
      aside { width:240px }
      .solid { background:rgb(10, 20, 30) }
      .messaging-root, .thread-pane { position:relative; background:rgb(10, 20, 30) }
      .messaging-root { height:100% }
    </style>
    <div id="root"><div id="app-shell-sidebar"><nav class="solid"></nav></div><main data-app-shell-main-surface="default">
      <div id="workspace">
        <div data-app-shell-main-pane><div data-app-shell-focus-area="main"></div></div>
        <aside data-app-shell-focus-area="right-panel" hidden>
          <div class="solid" id="panel"><div data-thread-find-target="conversation">
            <pre class="solid"></pre><textarea class="solid"></textarea>
          </div></div>
      </aside></div>
    </main></div>
    <script>
      (async () => {
        const image = document.createElement('canvas').toDataURL();
        Image.prototype.decode = async function () {
          Object.defineProperties(this, { naturalWidth: {value: 2}, naturalHeight: {value: 1} });
        };
        const paint = (${paint});
        const dotSelector = ${JSON.stringify(dotSelector)};
        const applied = await paint.call(document, image, dotSelector);
        const workspace = document.querySelector('#workspace');
        const panel = document.querySelector('#panel');
        const side = document.querySelector('aside');
        const layer = () => getComputedStyle(workspace, '::after');
        const solid = el => getComputedStyle(el).backgroundColor === 'rgb(10, 20, 30)';
        const checks = [applied, layer().backgroundImage.startsWith('url('), layer().width === '600px'];
        side.hidden = false;
        for (const width of [240, 370]) {
          side.style.width = width + 'px';
          checks.push(layer().width === '600px', layer().opacity === '0.18',
            getComputedStyle(panel).backgroundColor === 'rgba(0, 0, 0, 0)',
            [...document.querySelectorAll('pre, textarea, nav')].every(solid));
        }
        const sidebar = document.querySelector('#app-shell-sidebar');
        const left = getComputedStyle(sidebar, '::after');
        for (const width of [600, 500]) {
          document.querySelector('main').style.width = width + 'px';
          checks.push(left.backgroundImage === layer().backgroundImage,
            left.opacity === '0.1', left.pointerEvents === 'none', left.zIndex === '-1',
            left.backgroundSize === layer().backgroundSize,
            left.backgroundPositionX === (innerWidth - innerHeight * 2) / 2 + 'px',
            layer().backgroundPositionX === 'calc(100% + ' + (innerHeight * 2 - innerWidth) / 2 + 'px)',
            solid(document.querySelector('nav')));
        }
        const quick = document.createElement('div');
        quick.className = 'codex-extras-quick-chat';
        quick.innerHTML = '<div class="solid" id="composer"><textarea class="solid"></textarea></div>';
        side.classList.add('solid');
        panel.replaceChildren(quick);
        const transparent = el => getComputedStyle(el).backgroundColor === 'rgba(0, 0, 0, 0)';
        checks.push(transparent(side), transparent(panel), solid(quick.firstChild),
          solid(quick.querySelector('textarea')), layer().opacity === '0.18');
        panel.replaceChildren();
        checks.push(solid(side));
        checks.push(solid(panel));
        // Embedded Dot conversations have opaque messaging-root and thread-pane
        // surfaces. Switching routes should expose the same workspace image.
        const pane = document.querySelector('[data-app-shell-main-pane]');
        pane.innerHTML = '<div class="messaging-root messaging-embedded"><div class="thread-pane"><div class="message-bubble solid">Nugget</div><textarea class="solid"></textarea></div></div>';
        const dot = pane.firstElementChild;
        const thread = dot.firstElementChild;
        checks.push(transparent(dot), transparent(thread), solid(thread.firstElementChild),
          solid(thread.querySelector('textarea')), layer().opacity === '0.18',
          getComputedStyle(dot, '::after').backgroundImage === 'none');
        side.innerHTML = '<div class="messaging-root messaging-embedded"><div class="thread-pane"></div></div>';
        checks.push(solid(side.firstElementChild), solid(side.firstElementChild.firstElementChild));
        // A standalone Dot page uses its own wallpaper layer without a main pane.
        const standalone = document.createElement('main');
        standalone.setAttribute('data-app-shell-page-surface', 'true');
        standalone.append(dot);
        document.querySelector('[data-app-shell-main-surface]').replaceWith(standalone);
        checks.push(await paint.call(document, image, dotSelector), solid(dot), transparent(thread),
          getComputedStyle(dot, '::after').backgroundImage.startsWith('url('),
          getComputedStyle(dot, '::after').opacity === '0.18',
          getComputedStyle(dot, '::after').backgroundAttachment === 'fixed',
          solid(thread.firstElementChild), solid(thread.querySelector('textarea')));
        await paint.call(document, null, dotSelector);
        checks.push(solid(thread), getComputedStyle(dot, '::after').backgroundImage === 'none');
        document.body.textContent = checks.every(Boolean) ? 'PASS' : JSON.stringify([checks,left.backgroundPositionX,layer().backgroundPositionX,layer().backgroundSize,innerWidth,innerHeight]);
      })();
    </script>`);
    const output = execFileSync(process.env.CHROME_BIN, ['--headless', '--window-size=800,600', '--disable-gpu',
      '--user-data-dir=' + dir, '--virtual-time-budget=2000', '--dump-dom', 'file://' + html],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
    assert.match(output, /<body>PASS<\/body>/);
  });

test('folder takes priority, rotates, falls back to Ghostty and turns off independently', async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'extras-'));
  const folder = path.join(root, 'Wallpapers');
  fs.mkdirSync(folder);
  const config = path.join(root, 'wallpaper.conf');
  const sent = [];
  const watcher = followWallpaper(config, async (method, params) => {
    if (method === 'Runtime.callFunctionOn') sent.push(params.arguments[0].value);
    return { result: { result: { objectId: 'document', value: true } } };
  }, () => {}, folder);
  t.after(() => { watcher.stop(); fs.rmSync(root, {recursive:true}); });
  await watcher.ready('main');
  assert.deepEqual(sent, []);
  const image = name => fs.writeFileSync(path.join(folder, name), name);
  const last = () => Buffer.from(sent.at(-1).split(',')[1], 'base64').toString();
  image('a.jpg');
  image('notes.txt');
  await watcher.refresh();
  assert.equal(last(), 'a.jpg');
  await watcher.rotate();
  assert.equal(sent.length, 1);
  image('b.WEBP');
  fs.writeFileSync(config, 'background-image = ' + JSON.stringify(path.join(root, 'shared.png')));
  fs.writeFileSync(path.join(root, 'shared.png'), 'shared');
  await watcher.rotate();
  assert.equal(last(), 'b.WEBP');
  await watcher.rotate();
  assert.equal(last(), 'a.jpg');
  for (const name of ['a.jpg', 'b.WEBP']) fs.unlinkSync(path.join(folder, name));
  await watcher.refresh();
  assert.equal(last(), 'shared');
  image('off.txt');
  await watcher.refresh();
  assert.equal(sent.at(-1), null);
  fs.unlinkSync(path.join(folder, 'off.txt'));
  await watcher.refresh();
  assert.equal(last(), 'shared');
  fs.unlinkSync(config);
  await watcher.refresh();
  assert.equal(sent.at(-1), null);
});
