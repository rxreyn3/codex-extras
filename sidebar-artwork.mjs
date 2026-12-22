import fs from 'node:fs';
import path from 'node:path';

const groups = ['projectIds', 'projectNames', 'sectionIds', 'sectionNames'];
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function readLocal(file, limit) {
  const fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
  try {
    const { size, mode } = fs.fstatSync(fd);
    if ((mode & fs.constants.S_IFMT) !== fs.constants.S_IFREG || size > limit) {
      throw new Error('unsupported file');
    }
    const buffer = Buffer.alloc(size);
    const length = fs.readSync(fd, buffer, 0, size, 0);
    if (length !== size) throw new Error('file changed while reading');
    return buffer;
  } finally {
    fs.closeSync(fd);
  }
}

function readArtwork(directory, file) {
  try {
    const bytes = readLocal(path.join(directory, file), 256 * 1024);
    const png = /\.png$/i.test(file);
    if (png && !bytes.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex'))) return null;
    return 'data:image/' + (png ? 'png' : 'svg+xml') + ';base64,' + bytes.toString('base64');
  } catch {
    return null;
  }
}

function savedAssignments(directory) {
  try {
    const data = JSON.parse(readLocal(path.join(directory, 'assignments.json'), 1024 * 1024));
    if (!isObject(data) || !Object.values(data).every(value => typeof value === 'string')) {
      throw new Error('Invalid assignments');
    }
    return data;
  } catch (error) {
    if (error.code === 'ENOENT') return {};
    throw error;
  }
}

// Only the launcher writes this file. Merge synchronously across window callbacks.
export function saveAssignments(directory, pending) {
  if (!pending?.length || !fs.lstatSync(directory).isDirectory()) return;
  const saved = savedAssignments(directory);
  let changed = false;
  for (const [key, file] of pending) {
    if (!/^(project:|custom:).+/.test(key) || key.length > 512 ||
        !/^(devicon-|lucide-)[a-zA-Z0-9.-]+\.svg$/.test(file) || Object.hasOwn(saved, key)) continue;
    saved[key] = file;
    changed = true;
  }
  if (!changed) return;
  const data = JSON.stringify(saved, null, 2);
  if (Buffer.byteLength(data) > 1024 * 1024) throw new Error('Assignment limit reached');
  const target = path.join(directory, 'assignments.json');
  const temp = target + '.' + process.pid + '.tmp';
  const fd = fs.openSync(temp, 'wx', 0o600);
  try {
    try {
      fs.writeFileSync(fd, data);
    } finally {
      fs.closeSync(fd);
    }
    fs.renameSync(temp, target);
  } finally {
    fs.rmSync(temp, { force: true });
  }
}

export function readSidebarArtwork(directory) {
  try {
    if (!fs.lstatSync(directory).isDirectory()) return {};
    const config = JSON.parse(readLocal(path.join(directory, 'icons.json'), 64 * 1024).toString('utf8'));
    if (!isObject(config) || config.enabled !== true) return {};
    const rules = {};
    let count = 0;
    for (const group of groups) {
      if (!Object.hasOwn(config, group)) continue;
      if (!isObject(config[group])) return {};
      rules[group] = Object.entries(config[group]);
      count += rules[group].length;
      if (count > 64 || rules[group].some(([key, file]) =>
        !key.trim() || typeof file !== 'string' || !/^[^/\\:\x00-\x1f]+\.(svg|png)$/i.test(file))) return {};
    }

    if (config.automatic === true) {
      const files = fs.readdirSync(directory).sort();
      for (const family of ['devicon', 'lucide']) {
        rules[family] = files.filter(file => file.startsWith(family + '-') &&
          /^[a-zA-Z0-9.-]+\.svg$/.test(file)).slice(0, 64).map(file => [file, file]);
      }
    }
    const images = new Map();
    for (const entries of Object.values(rules)) {
      for (const entry of entries) {
        const file = entry[1];
        if (!images.has(file)) images.set(file, readArtwork(directory, file));
        entry[1] = images.get(file);
      }
    }
    if (config.automatic === true) rules.saved = Object.entries(savedAssignments(directory));
    return rules;
  } catch {
    return {};
  }
}

function artworkDocument() {
  if (window === window.top && location.protocol === 'app:' && location.host === '-' &&
      location.pathname === '/index.html') return document;
  return null;
}

// Serialized into the desktop renderer. SVG bytes only enter image contexts, where
// Chromium disables scripting and external resources. No inline SVG or raw CSS.
export async function paintSidebarArtwork(rules) {
  const doc = this;
  const stateKey = Symbol.for('codex-more-details.sidebar-artwork');
  const previous = doc[stateKey];
  previous?.dispose?.();
  const state = { getPending: () => [] };
  doc[stateKey] = state;

  const { saved = [], ...imageRules } = rules;
  const assignments = new Map(saved);
  const urls = [...new Set(Object.values(imageRules).flat().map(([, url]) => url).filter(Boolean))];
  const decoded = await Promise.all(urls.map(async url => {
    if (!/^data:image\/(?:svg\+xml|png);base64,[A-Za-z0-9+/]+=*$/.test(url)) return false;
    const image = new Image();
    image.src = url;
    try {
      await image.decode();
      return image.naturalWidth > 0 && image.naturalHeight > 0;
    } catch {
      return false;
    }
  }));
  if (doc[stateKey] !== state || !decoded.some(Boolean)) return;

  const indexes = new Map(urls.flatMap((url, i) => decoded[i] ? [[url, i]] : []));
  const attr = 'data-codex-more-details-artwork';
  const prefix = 'data-app-action-sidebar-';
  const project = '[' + prefix + 'project-row]';
  const section = '[' + prefix + 'section]';
  const containerId = 'data-sidebar-project-container-id';
  const custom = '[' + containerId + '^="custom:"]';

  const style = doc.createElement('style');
  const projectArt = `#app-shell-sidebar ${project}:not(:focus-visible,:has(:focus-visible),[data-sidebar-drag-cover="true"] *) .icon-leading-slot span[${containerId}][${attr}]`;
  const sectionArt = `#app-shell-sidebar button[${prefix}section-toggle][${attr}]`;
  style.textContent = `
    @media (hover: hover) {
      ${projectArt} > * { opacity: 0 !important; }
      ${projectArt}::before { content: ""; position: absolute; width: 16px; height: 16px;
        background: var(--codex-more-details-artwork) center / contain no-repeat; pointer-events: none; }
    }
    ${sectionArt}::before { content: ""; flex: 0 0 14px; height: 14px;
      background: var(--codex-more-details-artwork) center / contain no-repeat; pointer-events: none; }
    ${[...indexes].map(([url, i]) =>
      `#app-shell-sidebar [${attr}="${i}"] { --codex-more-details-artwork: url("${url}"); }`).join('\n')}
  `;
  doc.head.append(style);

  const marked = new Set();
  const maps = Object.fromEntries(Object.entries(rules).map(([group, entries]) => [group, new Map(entries)]));
  const pending = new Map();
  state.getPending = () => [...pending];
  const usage = new Map();
  function countIcon(url) {
    if (url) usage.set(url, (usage.get(url) ?? 0) + 1);
  }
  for (const [key, file] of assignments) {
    const pool = key.startsWith('project:') ? maps.devicon : maps.lucide;
    countIcon(pool?.get(file));
  }
  for (const group of [maps.projectIds, maps.projectNames, maps.sectionIds, maps.sectionNames]) {
    for (const url of group?.values() ?? []) countIcon(url);
  }
  function automatic(key, pool) {
    if (!pool) return;
    if (assignments.has(key)) return pool.get(assignments.get(key));
    const available = [...pool].filter(([, url]) => indexes.has(url));
    if (!available.length) return;
    const minimum = Math.min(...available.map(([, url]) => usage.get(url) ?? 0));
    const choices = available.filter(([, url]) => (usage.get(url) ?? 0) === minimum);
    const [file, url] = choices[Math.floor(Math.random() * choices.length)];
    countIcon(url);
    assignments.set(key, file);
    pending.set(key, file);
    return url;
  }
  const unique = (elements, key) => {
    const matches = new Map();
    for (const element of elements) {
      const value = key(element);
      if (value) matches.set(value, matches.has(value) ? null : element);
    }
    return matches;
  };
  let sidebar;
  function refresh() {
    sidebar = doc.querySelector('#root #app-shell-sidebar');
    const next = new Map();
    if (sidebar) {
      const projects = [...sidebar.querySelectorAll(project)];
      const sections = [...sidebar.querySelectorAll(section)];
      const mark = (elements, id, label, slot, idRules, nameRules) => {
        const byId = unique(elements, id);
        const byName = unique(elements, label);
        for (const element of elements) {
          const key = id(element);
          const name = label(element);
          const target = slot(element);
          if (!target) continue;
          let url;
          if (idRules?.has(key)) {
            if (byId.get(key) === element) url = idRules.get(key);
          } else if (nameRules?.has(name)) {
            if (byName.get(name) === element) url = nameRules.get(name);
          } else if (key && byId.get(key) === element) {
            url = elements === projects ? automatic('project:' + key, maps.devicon) : automatic(key, maps.lucide);
          }
          if (indexes.has(url)) next.set(target, indexes.get(url));
        }
      };
      mark(projects, row => row.getAttribute(prefix + 'project-id'),
        row => row.getAttribute(prefix + 'project-label'), row => {
          const slots = row.querySelectorAll('.icon-leading-slot > span[' + containerId + '], ' +
            '.icon-leading-slot > span > span[' + containerId + ']');
          return slots.length === 1 && slots[0].closest(project) === row &&
            slots[0].getAttribute(containerId) === 'project:' + row.getAttribute(prefix + 'project-id') ? slots[0] : null;
        }, maps.projectIds, maps.projectNames);
      mark(sections, heading => heading.parentElement?.matches(custom) && heading.parentElement.getAttribute(containerId),
        heading => heading.getAttribute(prefix + 'section-heading'), heading => {
          if (!heading.parentElement?.matches(custom)) return null;
          const toggles = [...heading.querySelectorAll('h2 > button[' + prefix + 'section-toggle]')]
            .filter(button => button.closest(section) === heading);
          return toggles.length === 1 ? toggles[0] : null;
        }, maps.sectionIds, maps.sectionNames);
    }
    // A drag overlay or a remounted sidebar can clone a previously decorated node.
    for (const element of sidebar?.querySelectorAll('[' + attr + ']') ?? []) marked.add(element);
    for (const element of marked) if (!next.has(element)) element.removeAttribute(attr);
    marked.clear();
    for (const [element, index] of next) {
      element.setAttribute(attr, index);
      marked.add(element);
    }
  }

  const observer = new MutationObserver(records => {
    if (!sidebar?.isConnected || records.some(({ target }) => sidebar.contains(target))) refresh();
  });
  observer.observe(doc.body, {
    subtree: true, childList: true, attributes: true,
    attributeFilter: ['id', prefix + 'project-row', prefix + 'project-id', prefix + 'project-label',
      prefix + 'section', prefix + 'section-heading', prefix + 'section-toggle', containerId],
  });
  state.dispose = () => {
    observer.disconnect();
    for (const element of marked) element.removeAttribute(attr);
    style.remove();
  };
  refresh();
}

export function followSidebarArtwork(directory, send, log) {
  const pages = new Set();
  let current = JSON.stringify(readSidebarArtwork(directory));
  async function apply(session, snapshot) {
    try {
      const doc = await send('Runtime.evaluate', { expression: '(' + artworkDocument + ')()' }, session);
      const objectId = doc.result?.result?.objectId;
      if (!objectId) return;
      try {
        if (!pages.has(session) || snapshot !== current) return;
        const rules = JSON.parse(snapshot);
        const result = await send('Runtime.callFunctionOn', {
          objectId, functionDeclaration: paintSidebarArtwork.toString(),
          arguments: [{ value: rules }], awaitPromise: true,
        }, session);
        if (result.result?.exceptionDetails) log('Sidebar artwork update failed');
        else if (rules.saved) await collect(session);
      } finally {
        await send('Runtime.releaseObject', { objectId }, session);
      }
    } catch {
      log('Sidebar artwork update failed');
    }
  }
  async function collect(session) {
    try {
      const response = await send('Runtime.evaluate', {
        expression: '(' + artworkDocument + ')()?.[Symbol.for("codex-more-details.sidebar-artwork")]?.getPending()',
        returnByValue: true,
      }, session);
      if (pages.has(session)) saveAssignments(directory, response.result?.result?.value);
    } catch {
      log('Could not save sidebar assignments');
    }
  }
  const timer = setInterval(() => {
    const rules = readSidebarArtwork(directory);
    if (rules.saved) for (const session of pages) collect(session);
    const snapshot = JSON.stringify(rules);
    if (snapshot === current) return;
    current = snapshot;
    for (const session of pages) apply(session, snapshot);
  }, 1000).unref();
  return {
    ready(session) {
      pages.add(session);
      if (current !== '{}') return apply(session, current);
    },
    detach(session) { pages.delete(session); },
    stop() { clearInterval(timer); },
  };
}
