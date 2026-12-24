import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { saveAssignments, followSidebarArtwork, paintSidebarArtwork, readSidebarArtwork } from './sidebar-artwork.mjs';

const samples = fileURLToPath(new URL('sidebar-artwork/', import.meta.url));

function fixture(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'sidebar-artwork-'));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  return directory;
}

test('automatic picks persist across reloads and the first window wins', t => {
  const dir = fixture(t);
  const config = path.join(dir, 'icons.json');
  fs.writeFileSync(config, JSON.stringify({ enabled: true, automatic: true }));
  fs.copyFileSync(path.join(samples, 'orbit.svg'), path.join(dir, 'devicon-one.svg'));
  saveAssignments(dir, [['project:1', 'devicon-one.svg']]);
  saveAssignments(dir, [['project:1', 'devicon-two.svg'], ['custom:2', 'lucide-two.svg']]);
  const rules = readSidebarArtwork(dir);
  assert.deepEqual(rules.saved, [['project:1', 'devicon-one.svg'], ['custom:2', 'lucide-two.svg']]);
  assert.match(rules.devicon[0][1], /^data:image/);
  fs.writeFileSync(config, JSON.stringify({ enabled: true }));
  assert.deepEqual(readSidebarArtwork(dir), {});
});

test('loads only enabled mappings to local regular image files', t => {
  const dir = fixture(t);
  const config = path.join(dir, 'icons.json');
  const write = value => fs.writeFileSync(config, JSON.stringify(value));
  fs.copyFileSync(path.join(samples, 'orbit.svg'), path.join(dir, 'orbit.svg'));
  fs.copyFileSync(path.join(samples, 'beacon.png'), path.join(dir, 'beacon.png'));
  fs.symlinkSync(path.join(samples, 'beacon.png'), path.join(dir, 'link.png'));
  assert.deepEqual(readSidebarArtwork(dir), {});
  write({ enabled: false, projectNames: { Workshop: 'orbit.svg' } });
  assert.deepEqual(readSidebarArtwork(dir), {});
  write({ enabled: true, projectNames: { Workshop: '../orbit.svg' } });
  assert.deepEqual(readSidebarArtwork(dir), {});
  write({ enabled: true, projectNames: { Workshop: 'orbit.svg', Other: 'link.png' },
    sectionIds: { 'custom:42': 'beacon.png', 'custom:43': 'missing.svg' } });
  const result = readSidebarArtwork(dir);
  assert.match(result.projectNames[0][1], /^data:image\/svg\+xml;base64,/);
  assert.equal(result.projectNames[1][1], null);
  assert.match(result.sectionIds[0][1], /^data:image\/png;base64,/);
  assert.equal(result.sectionIds[1][1], null);
  fs.writeFileSync(config, '{');
  assert.deepEqual(readSidebarArtwork(dir), {});
});

test('picks the app document and sends changes, including artwork replacement, removal and disabling', async t => {
  const dir = fixture(t);
  const config = path.join(dir, 'icons.json');
  const art = path.join(dir, 'orbit.svg');
  fs.copyFileSync(path.join(samples, 'orbit.svg'), art);
  const write = enabled => fs.writeFileSync(config, JSON.stringify({ enabled, projectIds: { id: 'orbit.svg' } }));
  write(true);
  const updates = [];
  const send = async (method, params, session) => {
    if (method === 'Runtime.evaluate') {
      const window = {};
      window.top = window;
      const location = new URL(session);
      const document = {};
      const doc = vm.runInNewContext(params.expression, { window, location, document });
      return { result: { result: doc ? { objectId: session } : {} } };
    }
    if (method === 'Runtime.callFunctionOn') updates.push([session, params.arguments[0].value]);
    return { result: {} };
  };
  const artwork = followSidebarArtwork(dir, send, () => {});
  t.after(() => artwork.stop());
  const main = 'app://-/index.html?restoreLastRoute=true';
  await artwork.ready('https://example.org/index.html');
  await artwork.ready('app://-/other.html');
  await artwork.ready(main);
  async function waitFor(count) {
    for (let i = 0; updates.length < count && i < 50; i++) await delay(50);
    assert.deepEqual(updates.map(([session]) => session), Array(count).fill(main));
  }
  await waitFor(1);
  fs.renameSync(art, path.join(dir, 'old.svg'));
  fs.writeFileSync(art, '<svg xmlns="http://www.w3.org/2000/svg"/>');
  await waitFor(2);
  assert.notDeepEqual(updates[0], updates[1]);
  fs.unlinkSync(art);
  await waitFor(3);
  assert.deepEqual(updates[2][1], { projectIds: [['id', null]] });
  write(false);
  await waitFor(4);
  assert.deepEqual(updates[3][1], {});
  artwork.detach(main);
  await artwork.ready(main);
  assert.equal(updates.length, 4);
});

test('renders against the shipped sidebar structure and restores native controls',
  { skip: !process.env.CHROME_BIN }, async t => {
    const dir = fixture(t);
    const artwork = path.join(dir, 'artwork');
    fs.cpSync(samples, artwork, { recursive: true });
    fs.renameSync(path.join(artwork, 'icons.example.json'), path.join(artwork, 'icons.json'));
    const rules = readSidebarArtwork(artwork);
    // Browser fixture follows the structure in the installed 26.1215.61830 bundle.
    const html = path.join(dir, 'index.html');
    fs.writeFileSync(html, `<!doctype html><meta charset="UTF-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
    <style>
      body { margin: 0; background: #22242b; color: #eee; font: 14px system-ui; }
      #app-shell-sidebar { width: 248px; padding: 18px; background: #191b22; }
      [data-app-action-sidebar-project-row], h2 button, .icon-leading-slot {
        display: flex; align-items: center; gap: 7px;
      }
      .icon-leading-slot { position: relative; justify-content: center; width: 24px; height: 24px; }
      .icon-leading-slot > span { display: flex; align-items: center; justify-content: center; }
      #project, h2 button { border-radius: 6px; padding: 3px 6px; }
      #project:hover, h2 button:hover { background: #323541; }
      h2 { margin: 16px 0 0; font-size: inherit; }
      button { color: inherit; border: 0; background: transparent; font: inherit; }
      li { padding: 3px; color: #b6b9c5; }
      .show-disclosure { opacity: 0; position: absolute; }
      #project:hover .show-disclosure, #project:focus-within .show-disclosure { opacity: 1; }
    </style>
    <div id="root"><aside id="app-shell-sidebar">
      <div id="project" tabindex="0" role="button" aria-label="Orbit Workshop"
          data-app-action-sidebar-project-row data-app-action-sidebar-project-id="p1"
          data-app-action-sidebar-project-label="Orbit Workshop">
        <span class="icon-leading-slot" role="presentation">
          <span><span id="icon" data-sidebar-project-container-id="project:p1"><span>◇</span></span></span>
          <span class="show-disclosure" aria-hidden="true">⌄</span>
        </span>
        <span>Orbit Workshop</span>
      </div>
      <div id="custom" data-sidebar-project-container-id="custom:s1">
        <section data-app-action-sidebar-section data-app-action-sidebar-section-heading="Beacon Notes">
          <div><h2><button aria-expanded="true" data-app-action-sidebar-section-toggle>
            <span>Beacon Notes</span><span aria-hidden="true">⌄</span>
          </button></h2></div>
          <ul><li>Sketches</li><li>References</li></ul>
        </section>
      </div>
    </aside></div>
    <script>
    // Keep virtual time ticking while Chromium decodes images on worker threads.
    // Otherwise --dump-dom can jump to the deadline before the promises resolve.
    const clock = setInterval(() => {}, 4);
    (async () => {
      const paint = rules => (${paintSidebarArtwork}).call(document, rules);
      const rules = ${JSON.stringify(rules)};
      await paint(rules);
      const attr = 'data-codex-more-details-artwork';
      const sidebar = document.querySelector('aside');
      const project = document.getElementById('project');
      const icon = document.getElementById('icon');
      const custom = document.getElementById('custom');
      const toggle = custom.querySelector('button');
      const painted = element => getComputedStyle(element, '::before').backgroundImage.startsWith('url(');
      if (new URLSearchParams(location.search).has('preview')) return;
      const checks = [icon.hasAttribute(attr), painted(toggle), toggle.textContent.includes('Beacon Notes')];
      if (matchMedia('(hover: hover)').matches) {
        checks.push(painted(icon), getComputedStyle(icon.firstElementChild).opacity === '0');
      }
      // Force the hover branch even when headless Chrome parks the pointer outside the row.
      const sheet = document.head.lastElementChild;
      const original = sheet.textContent;
      sheet.textContent = original.replaceAll(':hover', '.simulate-hover');
      project.classList.add('simulate-hover');
      checks.push(painted(icon), getComputedStyle(icon.firstElementChild).opacity === '0');
      project.classList.remove('simulate-hover');
      sheet.textContent = original;
      project.focus();
      checks.push(!painted(icon), getComputedStyle(icon.firstElementChild).opacity === '1',
        getComputedStyle(project.querySelector('.show-disclosure')).opacity === '1');
      project.blur();
      toggle.onclick = () => {
        toggle.setAttribute('aria-expanded', 'false');
        custom.querySelector('ul').hidden = true;
      };
      toggle.focus();
      toggle.click();
      checks.push(document.activeElement === toggle, toggle.getAttribute('aria-expanded') === 'false',
        custom.querySelector('ul').hidden, painted(toggle));
      const auto = {
        devicon: [['devicon-one.svg', rules.projectNames[0][1]]],
        lucide: [['lucide-one.svg', rules.sectionNames[0][1]]],
      };
      const pending = () => document[Symbol.for('codex-more-details.sidebar-artwork')].getPending();
      const random = Math.random;
      Math.random = () => 0;
      const pool = [...auto.lucide, ['lucide-two.svg', rules.projectNames[0][1]]];
      await paint({ lucide: pool, saved: [['custom:old', 'lucide-one.svg']] });
      checks.push(new Map(pending()).get('custom:s1') === 'lucide-two.svg');
      await paint({ lucide: pool, sectionIds: [['custom:manual', rules.sectionNames[0][1]]] });
      checks.push(new Map(pending()).get('custom:s1') === 'lucide-two.svg');
      await paint({ lucide: pool });
      for (let i = 0; i < 3; i++) {
        const extra = custom.cloneNode(true);
        extra.setAttribute('data-sidebar-project-container-id', 'custom:extra' + i);
        sidebar.append(extra);
        await Promise.resolve();
        extra.remove();
      }
      checks.push(pending().map(([, file]) => file).join() ===
        'lucide-one.svg,lucide-two.svg,lucide-one.svg,lucide-two.svg');
      Math.random = random;
      await paint(auto);
      const picks = new Map(pending());
      checks.push(picks.get('project:p1') === 'devicon-one.svg', picks.get('custom:s1') === 'lucide-one.svg',
        painted(toggle), painted(icon));
      const added = custom.cloneNode(true);
      added.setAttribute('data-sidebar-project-container-id', 'custom:new');
      sidebar.append(added);
      await Promise.resolve();
      checks.push(new Map(pending()).get('custom:new') === 'lucide-one.svg');
      added.remove();
      await paint({ ...auto, saved: [...picks] });
      checks.push(!pending().length, painted(toggle), painted(icon));
      await paint({ ...auto, ...rules });
      checks.push(!pending().length);
      await paint(rules);
      const duplicate = custom.cloneNode(true);
      duplicate.setAttribute('data-sidebar-project-container-id', 'custom:s2');
      sidebar.append(duplicate);
      await Promise.resolve();
      checks.push(!painted(toggle), !painted(duplicate.querySelector('button')));
      await paint({ ...rules, sectionIds: [['custom:s1', rules.sectionNames[0][1]]] });
      checks.push(painted(toggle), !painted(duplicate.querySelector('button')));
      toggle.firstElementChild.textContent = 'Reviews';
      toggle.closest('section').setAttribute('data-app-action-sidebar-section-heading', 'Reviews');
      await Promise.resolve();
      checks.push(painted(toggle), toggle.firstElementChild.textContent === 'Reviews');
      toggle.removeAttribute('data-app-action-sidebar-section-toggle');
      await Promise.resolve();
      checks.push(!painted(toggle), !toggle.hasAttribute(attr));
      const replaced = sidebar.cloneNode(true);
      sidebar.replaceWith(replaced);
      await Promise.resolve();
      checks.push(replaced.querySelector('#icon').hasAttribute(attr), !icon.hasAttribute(attr));
      await paint({ projectIds: [['p1', 'data:image/svg+xml;base64,YmFk']] });
      checks.push(!document.querySelector('[' + attr + ']'));
      await paint(rules);
      await paint({});
      checks.push(!document.querySelector('[' + attr + ']'), !document.head.querySelector('style:last-child').textContent.includes(attr));
      document.body.textContent = checks.every(Boolean) ? 'PASS' : JSON.stringify(checks);
    })().catch(error => { document.body.textContent = error.stack; }).finally(() => clearInterval(clock));
    </script>`);
    const url = pathToFileURL(html).href;
    const run = (options, address) => execFileSync(process.env.CHROME_BIN, [
      '--headless', '--disable-gpu', '--window-size=420,270', '--user-data-dir=' + dir,
      '--virtual-time-budget=30000', ...options, address,
    ], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
    assert.match(run(['--dump-dom'], url), /<body>PASS<\/body>/);
    if (process.env.SIDEBAR_PREVIEW) run(['--screenshot=' + process.env.SIDEBAR_PREVIEW], url + '?preview');
  });

test('Quick Chat accent follows saved chat IDs and yields to selection',
  { skip: !process.env.CHROME_BIN }, t => {
    const dir = fixture(t);
    const html = path.join(dir, 'quick.html');
    const dock = execFileSync('/usr/bin/python3', ['-B', '-c',
      'from more_details_patch import DOCK_JS; print(DOCK_JS)'], { encoding: 'utf8' });
    fs.writeFileSync(html, `<!doctype html><meta charset="utf-8">
      <style>
        a {display:flex; width:210px; font:14px/20px system-ui}
        [data-thread-title] {flex:1; min-width:0}
        [dir=auto] {display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
      </style>
      <div id="app-shell-sidebar">
        <div data-sidebar-archive-chatgpt-id="saved"><a><span data-thread-title><span dir="auto">Sunset</span></span></a></div>
        <div data-sidebar-archive-chatgpt-id="regular"><span data-thread-title>Sunset</span></div>
      </div>
      <script>
      ${dock}
      const SESSION={}, SERVERID={}, React={useEffect:fn=>fn()};
      // The desktop app uses separate hooks for plain values and keyed lookups.
      const render=(id,session)=>__qcUseMarkers(React,{
        y:key=>key===SESSION?session:undefined,
        _:(key,arg)=>key===SERVERID&&arg==="temp"?id:null
      });
      const row=document.querySelector('[data-sidebar-archive-chatgpt-id]');
      const title=row.querySelector('span');
      const bolt=()=>getComputedStyle(title,'::before').content!=='none';
      const tint=()=>getComputedStyle(row).backgroundImage.includes('linear-gradient');
      const chat={conversationId:"temp",selectedTextSourceConversationId:"source"};
      render(null,chat);
      const checks=[!bolt(),!tint()];
      render("saved",chat);
      checks.push(bolt(),tint());
      const label=title.firstElementChild;
      const aligned=()=>title.offsetHeight===20 && label.getBoundingClientRect().left-title.getBoundingClientRect().left>=16;
      checks.push(aligned());
      label.textContent="Renamed with a much longer title that needs truncation";
      checks.push(aligned(),label.scrollWidth>label.clientWidth);
      row.firstChild.setAttribute('aria-current','page');
      checks.push(bolt(),!tint());
      row.firstChild.removeAttribute('aria-current');
      row.setAttribute('data-sidebar-archive-chatgpt-id','regular');
      checks.push(!bolt(),!tint());
      render("regular",{conversationId:"temp"});
      checks.push(!bolt());
      document.querySelector('#codex-extras-quick-markers').remove();
      render(null,null);
      row.setAttribute('data-sidebar-archive-chatgpt-id','saved');
      checks.push(bolt(),tint());
      document.body.textContent=checks.every(Boolean)?'PASS':JSON.stringify(checks);
      </script>`);
    const result = execFileSync(process.env.CHROME_BIN, [
      '--headless', '--disable-gpu', '--user-data-dir=' + dir, '--dump-dom', pathToFileURL(html).href,
    ], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
    assert.ok(result.includes('<body>PASS</body>'), result.slice(-150));
  });
