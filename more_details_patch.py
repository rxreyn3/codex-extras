#!/usr/bin/env python3
"""Restore the "More details" -> Quick Chat action in the Codex selection menu.

ChatGPT/Codex desktop 26.1007.x dropped the `onMoreDetails` wiring from the
Codex thread selection overlay and deleted the "start Quick Chat from selected
text" helper (see openai/codex#52483). This script ports the 26.1002.52244
implementation back into the 26.1212, 26.1215 and 26.1218 desktop apps:

  * The Quick Chat state module gets the selected-text Quick Chat starter back.
    It sends "Tell me more about this" with the selection + source message as a
    targeted reply, exactly like 26.1002.
  * Every copy of the Codex thread selection overlay module passes an
    `onMoreDetails` handler into the shared selection menu, which still renders
    the button.
  * The Quick Chat host component registers a Quick Chat shortcut: Cmd-Shift-Space
    (or Option-Space, if the global "Toggle Mini" shortcut is cleared) toggles
    the floating Quick Chat panel while ChatGPT is frontmost. 26.1007 removed the
    standalone Quick Chat window from the main process, so this cannot be global.

The bundle is read from ChatGPT.app's webview.asar (app.asar before 26.1123)
without modifying it. Each chunk is an ES module whose `__webpack_modules__`
table holds one function per source module; Node imports a chunk (which only
defines those functions) to get exact module boundaries. Code is located by its
structure rather than by minified names, names in other modules are reached
through the module loader and the modules' own export maps, and every patched
chunk must pass `node --check`. If anything doesn't match, --emit fails and
writes nothing.

The patched chunks are served at runtime by inject.mjs (via launch.sh). The app
bundle itself is never modified: Electron reads its asar integrity hash through
the code signature, so an edited bundle aborts at launch.

Usage:
  python3 more_details_patch.py --emit DIR [--app /Applications/ChatGPT.app]
"""
import argparse
import collections
import json
import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

APP = "/Applications/ChatGPT.app"
MARKER = "__qcMDRun"
I = r"[\w$]+"     # a minified identifier
M = rf"{I}\.{I}"  # a member of another module, as a module sees it: `a.G` for `var a=n("ChYf")`

# Prints {module id: [start, end, params]} for a chunk, in code points, using V8's own parse of its module table.
MODMAP_JS = r"""
import fs from 'node:fs'; import { pathToFileURL } from 'node:url';
const file = process.argv[2], src = fs.readFileSync(file, 'utf8');
const high = (s) => (s.match(/[\uD800-\uDBFF]/g) ?? []).length;
const { __webpack_modules__: table } = await import(pathToFileURL(file));
const out = {}; let from = 0, cp = 0;
for (const [id, fn] of Object.entries(table ?? {})) {
  const text = fn.toString(), at = src.indexOf(text, from);
  if (at < 0) throw new Error(`module ${id} not located`);
  cp += at - from - high(src.slice(from, at));
  const len = text.length - high(text);
  out[id] = [cp, cp + len, text.slice(text.indexOf('(') + 1, text.indexOf(')'))];
  cp += len; from = at + text.length;
}
console.log(JSON.stringify(out));
"""


class PatchError(Exception):
    pass


# ---------------------------------------------------------------- asar I/O

def read_asar(path):
    with open(path, "rb") as f:
        four, hsize, _, slen = struct.unpack("<IIII", f.read(16))
        if four != 4:
            raise PatchError("unexpected asar pickle header")
        raw = f.read(slen)
    return json.loads(raw), raw, 8 + hsize


def walk(node, prefix=""):
    for name, child in node.get("files", {}).items():
        p = f"{prefix}/{name}" if prefix else name
        if "files" in child:
            yield from walk(child, p)
        else:
            yield p, child


def read_file(asar, base, node):
    with open(asar, "rb") as f:
        f.seek(base + int(node["offset"]))
        return f.read(node["size"])


def one(pattern, text, what):
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise PatchError(f"{what}: expected 1 match, found {len(matches)}")
    return matches[0]


def node_binary():
    node = shutil.which("node")
    if node is None:
        raise PatchError("node not found")
    return node


# ------------------------------------------------------------------ the bundle

class Module:
    """One module factory, `id(module,exports,require){...}`, in one chunk. A module can appear in several chunks."""

    def __init__(self, chunk, mid, start, end, params):
        self.chunk, self.id, self.start, self.end = chunk, mid, start, end
        self.exports, self.require = (params + ["", ""])[1:3]

    @property
    def key(self):
        return self.chunk, self.id


class Bundle:
    """The webview's JavaScript chunks in their asar, read on demand and patched module by module in memory."""

    def __init__(self, asar, workdir):
        header, _, self.base = read_asar(asar)
        self.asar, self.workdir = asar, workdir
        self.nodes = {path.rsplit("/", 1)[1]: node for path, node in walk(header)
                      if path.startswith("webview/assets/") and path.endswith(".js") and "unpacked" not in node}
        self.raw, self.src, self.maps, self.hits, self.patched = {}, {}, {}, {}, {}
        with open(os.path.join(workdir, "modmap.mjs"), "w") as f:
            f.write(MODMAP_JS)

    def scan(self, hints):
        """Read every chunk once, noting which chunks contain each hint and keeping only those."""
        hints = [h for h in hints if h not in self.hits]
        found = {h: [] for h in hints}
        with open(self.asar, "rb") as f:
            for name, node in self.nodes.items():
                if name in self.raw:
                    data = self.raw[name]
                else:
                    f.seek(self.base + int(node["offset"]))
                    data = f.read(node["size"])
                for h in hints:
                    if h.encode() in data:
                        found[h].append(name)
                        self.raw[name] = data
        self.hits.update(found)

    def source(self, chunk):
        if chunk not in self.src:
            if chunk not in self.raw:
                self.raw[chunk] = read_file(self.asar, self.base, self.nodes[chunk])
            self.src[chunk] = self.raw[chunk].decode("utf-8")
        return self.src[chunk]

    def modules(self, chunk):
        if chunk not in self.maps:
            path = os.path.join(self.workdir, chunk.replace(".js", ".mjs"))
            with open(path, "wb") as f:
                f.write(self.raw[chunk] if chunk in self.raw else self.source(chunk).encode())
            r = subprocess.run([node_binary(), os.path.join(self.workdir, "modmap.mjs"), path],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise PatchError(f"couldn't read the module table of {chunk}:\n{r.stderr[-1000:]}")
            self.maps[chunk] = [Module(chunk, mid, s, e, p.split(",")) for mid, (s, e, p) in json.loads(r.stdout).items()]
        return self.maps[chunk]

    def module_at(self, chunk, pos):
        for mod in self.modules(chunk):
            if mod.start <= pos < mod.end:
                return mod
        raise PatchError(f"no module at {chunk}:{pos}")

    def module(self, chunk, mid):
        for mod in self.modules(chunk):
            if mod.id == mid:
                return mod
        raise PatchError(f"{chunk} has no module {mid}")

    def text(self, mod):
        return self.patched.get(mod.key) or self.source(mod.chunk)[mod.start:mod.end]

    def set_text(self, mod, text):
        self.patched[mod.key] = text

    def find(self, pattern, what, hint, count=1):
        """[(module, match)] for pattern in chunks containing hint; count=None allows any number above zero."""
        self.scan([hint])
        found = []
        for chunk in self.hits[hint]:
            src = self.source(chunk)
            for m in re.finditer(pattern, src):
                found.append((self.module_at(chunk, m.start()), m))
        if (len(found) != count) if count else not found:
            raise PatchError(f"{what}: expected {count or 'at least 1'} match(es), found {len(found)}")
        for mod, _ in found:
            if MARKER in self.source(mod.chunk)[mod.start:mod.end]:
                raise PatchError(f"{mod.chunk} is already patched")
        return found

    def output(self):
        """{chunk: patched source} for every chunk with a patched module."""
        out = {}
        for chunk in sorted({c for c, _ in self.patched}):
            src = self.source(chunk)
            for mod in sorted((m for m in self.modules(chunk) if m.key in self.patched), key=lambda m: -m.start):
                src = src[:mod.start] + self.patched[mod.key] + src[mod.end:]
            out[chunk] = src
        return out


# ------------------------------------------------------------------ linking

def module_var(b, mod, var):
    """The module id a module-level `var x=require("id")` in mod refers to."""
    m = re.search(rf'(?<![\w$.]){re.escape(var)}={re.escape(mod.require)}\("([^"]+)"\)', b.text(mod))
    if m is None:
        raise PatchError(f"{mod.id}: no module variable {var}")
    return m.group(1)


def skip(text, j):
    """Index just past the string, template literal or bracketed span starting at text[j]."""
    q = text[j]
    if q in "\"'":
        j += 1
        while text[j] != q:
            j += 2 if text[j] == "\\" else 1
        return j + 1
    if q == "`":
        j += 1
        while text[j] != "`":
            if text[j] == "\\":
                j += 2
            elif text.startswith("${", j):
                j = skip(text, j + 1)
            else:
                j += 1
        return j + 1
    depth = 0
    while True:
        c = text[j]
        if c in "\"'`":
            j = skip(text, j)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1


def object_entries(text, i):
    """Top-level `key:value` entries of the object literal at text[i] == "{", and the index just past it."""
    entries, start, j = [], i + 1, i + 1
    while text[j] != "}":
        c = text[j]
        if c in "\"'`([{":
            j = skip(text, j)
            continue
        if c == ",":
            entries.append(text[start:j])
            start = j + 1
        j += 1
    entries.append(text[start:j])
    return [e for e in entries if e], j + 1


def export_map(b, mod):
    """(index of the first export object or None, {local or `x.y`: exported name}) from mod's `require.d(exports, ...)`
    calls. Their getter and value objects can hold inline functions (26.1103), so only plain names are read."""
    text, names, first = b.text(mod), {}, None
    for m in re.finditer(rf"{re.escape(mod.require)}\.d\({re.escape(mod.exports)},(?=\{{)", text):
        first = m.end() if first is None else first
        getters, j = object_entries(text, m.end())
        values, _ = object_entries(text, j + 1) if text.startswith(",{", j) else ([], j)
        for part, arrow in [(g, ":()=>") for g in getters] + [(v, ":") for v in values]:
            key, sep, value = part.partition(arrow)
            if sep and re.fullmatch(r"[\w$]+(?:\.[\w$]+)?", value):
                names.setdefault(value, key.strip('"'))
    return first, names


def export(b, mod, local, name=None):
    """The name mod exports local as, adding a getter export if it has none."""
    first, names = export_map(b, mod)
    if local in names:
        return names[local]
    name = name or f"__qc_{local}"
    text = b.text(mod)
    if first is not None:
        at = first + 1
        b.set_text(mod, text[:at] + f"{name}:()=>{local}," + text[at:])
    else:
        at = text.index("{") + 1
        b.set_text(mod, text[:at] + f"{mod.require}.d({mod.exports},{{{name}:()=>{local}}});" + text[at:])
    return name


def ref(b, mod, token):
    """(module id, export name) for a name as written in mod: `x.y` (a member of another module) or a local."""
    if "." in token:
        var, member = token.split(".", 1)
        return module_var(b, mod, var), member
    return mod.id, export(b, mod, token)


def prelude(b, mod, core_id):
    """Give mod a module-level loader alias and a guarded accessor for the patched Quick Chat module."""
    text = b.text(mod)
    if "__qcReq" not in text:
        at = text.index("{") + 1
        b.set_text(mod, text[:at] + f"var __qcReq={mod.require};function __qcCore(){{try{{return __qcReq(\"{core_id}\")}}"
                   "catch{return null}}" + text[at:])


def req(mid, name):
    return f'__qcReq("{mid}").{name}'


# ------------------------------------------------------------------ patterns

# In 26.1212 the bundler calls app helpers directly (a.b()), but React and
# its compiler runtime still use the indirect form ((0,a.b)()).
QC = r'\{name:"chatgpt\.quick-chat"\}'

# The toggle's header. The call that shows the panel, show(e,r.hasConversation), is looked up in its body.
TOGGLE_RE = rf"function ({I})\(e,t=\{{\}}\)\{{if\(!e\.get\(({M}),{QC}\)\.isCapable\)return;let n=e\.get\(({I})\),r=e\.get\(({I})\);"

# The new-session function opens the session with an inline function; its default supplies the id generator.
# Its other options vary (26.1103 added previewSession), so only the first is matched.
OPENER_RE = (rf"\((?P<fn>function\(e,\{{conversationId:t=(?P<newid>{M})\(\),contextSourceThread:[^}}]*\}}=\{{\}}\)"
             rf"\{{[^{{}}]*(?:\{{[^{{}}]*\}}[^{{}}]*)*\}})\)\(e,")

# 26.1215 computes the active thread and a fresh conversation inside the opener.
# Keep its session setup, but supply the conversation already prepared for the
# selection. The selected thread's context is attached by __qcPrep.
INLINE_OPENER_RE = (
    rf"\(function\(e,\{{projectId:(?P<project>{I}),projectName:(?P<name>{I}),"
    rf"(?P<options>preservePreviousSession:{I},pageOwnerKey:{I},previewSession:{I})\}}\)"
    rf"\{{var {I};let {I},{I},(?P<thread>{I})=\([^;]*?\{{threadId:{I},hostId:{I}\.get\({M},{I}\)\}}\),"
    rf"(?P<cid>{I})=(?P<newid>{M})\(\);(?P<body>{M}\(e,0\);[^{{}}]*"
    rf"\{{contextSourceThread:(?P=thread),conversationId:(?P=cid),hasConversation:!1,[^{{}}]*\}}[^{{}}]*\}})\)\(e,")


def session_opener(src):
    if re.search(OPENER_RE, src):
        m = one(OPENER_RE, src, "quick chat session opener")
        return m["fn"], m["newid"]
    m = one(INLINE_OPENER_RE, src, "inline quick chat session opener")
    fn = (f"function(e,{{conversationId:{m['cid']},contextSourceThread:{m['thread']}=null,"
          f"projectId:{m['project']}=null,projectName:{m['name']}=null,{m['options']}}}){{{m['body']}")
    return fn, m["newid"]


# The follow-up submit helper. 26.1117 declares callback variables between building the messages and sending.
# 26.1201 added leading options, so the conversation id's name is captured and both calls may start with others.
# 26.1204 first passes the metadata through a Focus-view step (off behind a flag), which More details doesn't need;
# 26.1209 inlines that step and adds merged model-picker options for user-initiated sends, spread into the send call.
# 26.1218.51550 calls a model resolver that can reject an unavailable selection.
SUBMIT_RE = (rf"let (?P<settings>{I})=(?:e\.get\((?P<model>{M})|(?P<resolver>{M})\(e\.get),"
             rf"(?P<cid>{I})\)(?(resolver);if\(null==(?P=settings)\)return!1;let [^;]+|(?:,[^;]*)?);"
             rf"e\.set\((?P<submitting>{M}),(?P=cid),!0\);"
             rf"try\{{let(?: |\{{[^{{}}]*\}}=(?:{M}|function\([^)]*\)\{{[^\n]*?\}})\(e,(?P=cid),[^;]*?\),)"
             rf"(?P<hints>{I})={I}\?\?e\.get\({M},(?P=cid)\),"
             rf"{I}=null=={I}\|\|0===(?P<prompt>{I})\.trim\(\)\.length\?void 0:(?P<build>{M})\(\{{"
             rf"(?:{I}:{I},)*messageMetadata:{I},(?:extraDeveloperInstructions:{I},)?oneTurnDeveloperInstructions:{I},prompt:(?P=prompt),"
             rf"systemHints:(?P=hints)(?:,targetedReply:{I})?\}}\),(?:[^;]*?,)?{I}=await (?P<send>{M})\(e,\{{"
             rf"(?:\.\.\.{I},|{I}:{I},)*conversationId:(?P=cid),")

# The pending message: since 26.1204 one atom per conversation holding the prompt, attachments and options, whose
# default is an exported empty object. More details sets it while sending and resets it to that object afterwards
# unless something newer replaced it, as the composer does.
PENDING_RE = (rf"(?P<empty>{I})=\{{(?:{I}:\[\],)*prompt:null(?:,{I}:\[\])*\}},"
              rf"(?P<pending>{I})={M}\((?:{M},)?e=>(?P=empty)\)")

SERVER_ID_RE = (rf"(?<![\w$.])({I})={M}\({M},\(e,\{{get:t\}}\)=>null==e\?null:{M}\(e\)\?t\({M},e\):"
                rf"{M}\(e\)\)")

STREAMING_RE = (rf"(?<![\w$.])({I})={M}\({M},\(e,\{{get:t\}}\)=>\{{let n={M}\(t,e\);if\(null==n\|\|!{I}\("
                rf"t\({I},e\)\)\)return!1;let r=t\({M},n\);return null==r\|\|t\({M},n\)!==r\}}\)")

# Calls of the message text extractor. Since 26.1103 it is an anonymous function in its module's export map, so
# it is found through its callers.
PLAIN_TEXT_RE = rf"({M})\({I},\{{includeCollapsedContent:!0\}}\)"

# The Quick Chat host component, up to and including its useLayoutEffect call. 26.1103 added a paneBody prop.
HOST_RE = (rf"\{{(?:{I}:{I},)*surfaceOwner:(?P<owner>{I})(?:,{I}:{I})*\}}=(?P<props>{I}),(?P<store>{I})={M}\({M}\);"
           rf"(?P<t>{I})\[0\]===Symbol\.for\(\"react\.memo_cache_sentinel\"\)\?\((?P<k>{I})={QC},(?P=t)\[0\]=(?P=k)\):"
           rf"(?P=k)=(?P=t)\[0\];let (?P<a>{I})={M}\((?P<bo>{M}),(?P=k)\)\.isCapable,(?P<o>{I})={M}\("
           rf"(?P<disabled>{M})\),(?P<s>{I})=(?P=a)&&!(?P=o);return\((?P=t)\[1\]!==(?P=s)\|\|(?P=t)\[2\]!==(?P=store)\?"
           rf"\((?P<c>{I})=\(\)=>\{{(?P=s)\|\|{M}\((?P=store)\)\}},(?P<l>{I})=\[(?P=s),(?P=store)\],"
           rf"(?P=t)\[1\]=(?P=s),(?P=t)\[2\]=(?P=store),(?P=t)\[3\]=(?P=c),(?P=t)\[4\]=(?P=l)\):\((?P=c)=(?P=t)\[3\],"
           rf"(?P=l)=(?P=t)\[4\]\),\(0,(?P<react>{I})\.useLayoutEffect\)\((?P=c),(?P=l)\),")

# The shared selection menu calls useIntl() right after defaulting its terminology prop.
USE_INTL_RE = rf"{I}=void 0===({I})\?\"task\":\1,{I}=({M})\(\),\[{I},{I}\]=\(0,{I}\.useState\)"

# The Codex thread selection overlay; rspack hoists the component's temporaries into the leading `let`.
OUTER_RE = (rf"function {I}\((?P<props>{I})\)\{{let (?:{I},)*(?P<t>{I})=\(0,(?P<cache>{I})\.c\)\((?P<size>\d+)\),"
            rf"\{{actions:{I},canOpenSideChat:{I},scopeToThread:{I},targetSelector:(?P<sel>{I})\}}=(?P=props),"
            rf"(?P<store>{I})={M}\({M}\),")


# ------------------------------------------------------- Quick Chat state

# The native paneBody accepts a portal target for both transcript and composer.
# Keep the existing host (and its React providers) mounted across tab switches.
DOCK_RE = (
    rf"\{{paneBody:(?P<input>{I})\}}={I},(?P<scope>{I})=(?P<atoms>{I})\.g\({I}\.G\),"
    rf"{I}={M}\(\),(?P<visible>{I})=(?P=atoms)\.y\((?P<core>{I})\.k\),"
    rf"(?P<blocked>{I})=(?P=atoms)\.y\({I}\),{I}=(?P=atoms)\.y\({M}\),"
    rf"(?P<state>{I})=(?P=atoms)\.y\({I}\),{I}=(?P=state)\.isPage\|\|(?P=state)\.isPreview,"
    rf"{I}=!{I}&&!(?P=state)\.hiddenForPageContent,(?P<body>{I})=[^;]+;"
    rf"(?P=state)\.isPage\?void 0===(?P=body)\|\|{I}\|\|\((?P=body)=null\):(?P=body)=void 0;"
)

DOCK_JS = r"""
var __qcDocks=new Map;
// Wait for the saved conversation ID. The initial local ID never appears in Recents.
function __qcUseMarkers(React,atoms){
  const session=atoms.y(SESSION);
  // The saved ID belongs to a family keyed by local conversation ID. The plain hook ignores that key.
  const saved=atoms._(SERVERID,session?.selectedTextSourceConversationId?session.conversationId:null);
  React.useEffect(()=>{
    const key="codex-extras-quick-markers";
    const valid=id=>typeof id==="string"&&/^[a-zA-Z0-9_-]{1,128}$/.test(id);
    function paint(id){
      let ids=[];
      try{
        const list=JSON.parse(localStorage.getItem(key));
        if(Array.isArray(list))ids=list.filter(valid).slice(-200);
      }catch{}
      if(valid(id)&&!ids.includes(id)){
        ids=[...ids.slice(-199),id];
        try{localStorage.setItem(key,JSON.stringify(ids))}catch{}
      }
      const style=document.getElementById(key)||document.createElement("style");
      if(!ids.length){style.remove();return}
      const row="#app-shell-sidebar :is("+ids.map(i=>'[data-sidebar-archive-chatgpt-id="'+i+'"]').join(",")+")";
      style.id=key;
      style.textContent=`
        ${row}:not(:hover,:focus-within,[aria-current="page"],[aria-selected="true"],[data-active="true"],:has([aria-current="page"],[aria-selected="true"])) {
          background-image:linear-gradient(90deg,rgba(119,223,205,.20),transparent min(72%,13rem));
        }
        ${row} [data-thread-title] {
          position:relative;padding-inline-start:1.3em;
        }
        ${row} [data-thread-title]::before {
          content:"";position:absolute;inset-inline-start:0;top:50%;transform:translateY(-50%);
          width:.92em;height:1em;background:#77dfcd;pointer-events:none;
          clip-path:polygon(60% 0,10% 57%,44% 57%,31% 100%,91% 40%,56% 40%,72% 0);
        }`;
      if(!style.isConnected)document.head.append(style);
    }
    const sync=event=>{if(event.key===key||event.key===null)paint()};
    paint(saved);
    window.addEventListener("storage",sync);
    return ()=>window.removeEventListener("storage",sync);
  },[saved]);
}
// Selection actions run in a thread scope. Match the shared session by identity.
function __qcReveal(thread){
  try{
    const session=thread.get(SESSION);
    if(session)for(const [app,reveal] of __qcDocks){
      if(app.get(SESSION)===session)return reveal();
    }
  }catch(error){console.warn("[codex-extras] Cannot focus Quick Chat",error)}
}
function __qcDock(React,panel,scope,app,hide){
  const id="codex-extras-quick-chat",body=document.createElement("div");
  body.className=id+" relative flex h-full min-h-0 flex-col px-4 pb-4";
  function Component(){
    const node=React.useRef(null),title=React.useRef(null);
    React.useLayoutEffect(()=>{
      node.current.appendChild(body);
      // The native pane sends its history and new-chat controls to this slot.
      const slot=__qcReq("vVjq").c,header=title.current;
      if(scope.get(slot)==null)scope.set(slot,header);
      return ()=>{
        body.remove();
        if(scope.get(slot)===header)scope.set(slot,null);
      };
    },[]);
    return React.createElement("div",{className:"flex h-full min-h-0 flex-col"},
      React.createElement("div",{ref:title,className:"flex shrink-0 items-center justify-between px-4"}),
      React.createElement("div",{ref:node,className:"min-h-0 flex-1"}));
  }
  const type={kind:id,Component,isAvailable:()=>true,showInNewTabLauncher:false};
  const owned=()=>scope.get(panel.tabs$).some(t=>t.tabId===id&&t.tabType===type);
  const reveal=()=>{
    if(!owned())return false;
    panel.activateTab(scope,id);
    return true;
  };
  function dispose(){
    if(__qcDocks.get(app)!==reveal)return;
    __qcDocks.delete(app);
    try{if(owned())panel.closeTab(scope,id,{recordCloseUndo:false})}
    catch(error){console.warn("[codex-extras] Cannot close Quick Chat tab",error)}
  }
  function mount(fallback){
    function fail(){
      if(__qcDocks.get(app)!==reveal)return;
      dispose();
      fallback();
    }
    try{
      if(scope.get(panel.tabs$).some(t=>t.tabId===id))return fallback();
      __qcDocks.set(app,reveal);
      panel.openTab(scope,type,{id,title:"Quick Chat",props:{},preserveExistingTabs:true,
        requiresWorkspaceReady:false,revealAndFocus:true,canUndoClose:()=>false,
        onRenderError:fail,onClose:()=>{
          if(__qcDocks.get(app)!==reveal)return;
          __qcDocks.delete(app);
          hide(app);
        }});
      if(!owned())return fail();
      // A refused or unrenderable tab must never swallow the conversation.
      const timer=setTimeout(()=>{
        if(!body.isConnected&&scope.get(panel.activeTab$)?.tabId===id)fail();
      },2000);
      return ()=>{clearTimeout(timer);dispose()};
    }catch(error){
      console.warn("[codex-extras] Quick Chat tab unavailable",error);
      if(__qcDocks.get(app)===reveal)fail();else fallback();
    }
  }
  return {body,mount};
}
function __qcUsePane(React,panel,scope,app,visible,mainChat,eligible=true){
  const enabled=visible&&eligible;
  // Remember only the native session hidden by navigation. Manual closes stay closed.
  const owner=React.useRef(null);
  React.useLayoutEffect(()=>{
    const previous=owner.current;
    const id=app.get(SESSION)?.conversationId;
    owner.current=null;
    if(enabled){
      if(previous?.app===app&&!previous.parked&&previous.mainChat!==mainChat){
        if(previous.mainChat!=null&&id!=null&&previous.id===id)
          owner.current={...previous,parked:true};
        CLOSE(app);
      }else owner.current={app,mainChat,id};
    }else if(!visible&&previous?.parked&&previous.app===app&&previous.id===id){
      if(previous.mainChat!==mainChat)owner.current=previous;
      else if(eligible)SHOW(app,true);
    }
  },[app,visible,eligible,mainChat]);
  const [failed,setFailed]=React.useState(null);
  const dock=React.useMemo(()=>enabled?__qcDock(React,panel,scope,app,CLOSE):null,
    [enabled,panel,scope,app]);
  React.useLayoutEffect(()=>{
    if(dock&&dock!==failed)return dock.mount(()=>setFailed(dock));
  },[dock,failed]);
  return dock&&dock!==failed?dock.body:undefined;
}
"""


def supports_dock(b):
    # Check the native portal and panel methods before enabling the host hook.
    for mid, hint, markers in (
        ("RSFt", "sidebar-organize-mode-v1", ("H:()=>", "o:()=>", "chatgpt-thread", "params.conversationId")),
        ("n4ib", "dockedTitle:", ('("vVjq")', "paneBody:", ".createPortal)", "renderComposer:", "inPane:")),
        ("yA04", "preserveExistingTabs", ("activateTab:", "openTab:", "closeTab:", "tabs$:", "activeTab$:")),
    ):
        b.scan([hint])
        if not any(mod.id == mid and all(marker in b.text(mod) for marker in markers)
                   for chunk in b.hits[hint] for mod in b.modules(chunk)):
            return False
    return True


def dock_host(text, react, core_id):
    # Only use the known panel and session contracts. Older builds retain the overlay.
    m = re.search(DOCK_RE, text)
    if not m or core_id != "etAd" or not all('("' + key + '")' in text for key in
                                              ("yA04", "K9HU", "HDKH", "KQsa")):
        return text
    state, core, atoms = m["state"], m["core"], m["atoms"]
    # The portal moves the transcript and composer, but the floating surface
    # still paints its frame and menu. Suppress only their original DOM parent.
    tail = text[m.end():]
    marker = '"data-quick-chat-host":!0'
    shell = rf'inert:!(?P<active>{I}),style:\{{visibility:{re.escape(state)}\.hiddenForPageContent\?'
    if tail.count(marker) != 1:
        return text
    before, marker, props = tail.partition(marker)
    if len(re.findall(shell, props)) != 1:
        return text
    props = re.sub(shell, rf'inert:!!__qcPane||!\g<active>,style:__qcPane?{{display:"none"}}:'
                          rf'{{visibility:{state}.hiddenForPageContent?', props)
    hook = (
        f'let __qcContext={atoms}.y({core}.g),__qcApp={atoms}.g(__qcReq("K9HU").u),'
        f'__qcRoutes=__qcReq("RSFt"),__qcThread={atoms}.y(__qcRoutes.o),__qcWork={atoms}.y(__qcRoutes.H),'
        f'__qcPane={core}.__qcUsePane({react},__qcReq("yA04").I,{m["scope"]},__qcApp,'
        f'{m["visible"]},__qcThread??(__qcWork==null?null:"work:"+__qcWork),'
        f'!{m["blocked"]}&&{state}.hasSession&&!{state}.isPreview&&'
        f'(!{state}.isPage||__qcContext?.kind==="codex")&&void 0==={m["input"]});'
        f'{core}.__qcUseMarkers({react},{atoms});'
        f'if(__qcPane){m["body"]}=__qcPane;'
    )
    return text[:m.end()] + hook + before + marker + props


def patch_core(b):
    [(core, m)] = b.find(TOGGLE_RE, "quick chat toggle", 'chatgpt.quick-chat"}).isCapable)return;let n=')
    src = b.text(core)
    toggle, bo, session = m.group(1), m.group(2), m.group(3)
    body = src[m.end() - core.start:src.index("}function ", m.end() - core.start)]
    show = one(rf"({I})\(e,r\.hasConversation\)", body, "quick chat toggle's show call").group(1)
    # 26.1218 inserts a compiler directive before the visibility update.
    visible = one(rf'function {re.escape(show)}\(e,t\)\{{(?:"use owl ic[0-9]+:[0-9]+";)?'
                  rf"let n=!e\.get\(({I})\);e\.set\(\1,!0\),e\.set\({I},n&&!t\?"
                  rf"\"welcome\":\"recent\"\),e\.set\(({I}),!0\)\}}", src, "quick chat visibility atom").group(2)
    opener, newid = session_opener(src)
    mark = one(rf"function ({I})\(e,t,n=\{{\}}\)\{{if\(!e\.get\({re.escape(bo)},{QC}\)\.isCapable\)return;let r=e\.get\("
               rf"{re.escape(session)}\);r\?\.conversationId!==t\|\|r\.hasConversation\|\|", src,
               "quick chat conversation-started").group(1)
    close = one(rf"function ({I})\(e,t=\{{\}}\)\{{{M}\(e,0\);let n=e\.get\({re.escape(visible)}\),r=e\.get\("
                rf"{re.escape(session)}\)", src, "quick chat close").group(1)
    # context(e, sourceThread) builds the Codex thread context with background subagents included, as More details
    # always asked for. 26.1103 inlined the underlying builder into it, so find the wrapper from its call. 26.1201
    # always includes background subagents and dropped that option, so any such flags are optional.
    call = one(rf"\(e,\{{(?:{I}:!0,)*sourceThread:t\}}\)\}}", src, "Codex context call")
    heads = list(re.finditer(rf"function ({I})\(e,t\)\{{return ", src[:call.start()]))
    if not heads:
        raise PatchError("Codex context builder not found")
    context = heads[-1].group(1)
    thread_host = one(rf"\{{threadId:({I}),hostId:{I}\.get\(({M}),\1\)\}}", src, "thread host atom").group(2)

    table = {"TOGGLE": toggle, "BO": bo, "SESSION": session, "SHOW": show, "VISIBLE": visible, "CLOSE": close,
             "OPENSESSION": opener, "NEWID": newid, "MARKSTARTED": mark, "CODEXCONTEXT": context,
             "THREADHOST": thread_host}

    [(mod, m)] = b.find(SUBMIT_RE, "ChatGPT submit helper", "oneTurnDeveloperInstructions:")
    model = req(*ref(b, mod, m["resolver"] or m["model"]))
    table["MODELSETTINGS"] = model if m["resolver"] else f"(get,id)=>get({model},id)"
    for key, group in (("SUBMITTING", "submitting"), ("BUILDMESSAGES", "build"), ("SEND", "send")):
        table[key] = req(*ref(b, mod, m[group]))
    [(mod, m)] = b.find(PENDING_RE, "pending message atom", "commentAttachments:[],prompt:null")
    table["PENDING"], table["PENDINGEMPTY"] = req(*ref(b, mod, m["pending"])), req(*ref(b, mod, m["empty"]))
    [(mod, m)] = b.find(SERVER_ID_RE, "server conversation id atom", "(e,{get:t})=>null==e?null:")
    table["SERVERID"] = req(*ref(b, mod, m.group(1)))
    [(mod, m)] = b.find(STREAMING_RE, "streaming atom", "return null==r||t(")
    table["STREAMING"] = req(*ref(b, mod, m.group(1)))
    extractors = {ref(b, mod, m.group(1)) for mod, m in b.find(PLAIN_TEXT_RE, "plain text extractor",
                                                               "includeCollapsedContent:!0", count=None)}
    if len(extractors) != 1:
        raise PatchError(f"plain text extractor: expected 1 function, found {sorted(extractors)}")
    table["PLAINTEXT"] = req(*extractors.pop())

    # The toast atom, as most modules in this chunk use it.
    toasts = collections.Counter(ref(b, b.module_at(core.chunk, t.start()), t.group(1))
                                 for t in re.finditer(rf"\.get\(({M})\)\.danger\(", b.source(core.chunk)))
    if not toasts:
        raise PatchError("toast atom not found")
    table["TOAST"] = req(*toasts.most_common(1)[0][0])

    # The host's capability gate also checks whether Quick Chat is disabled. Since 26.1204 the host module is copied
    # into several chunks; every copy is patched, and they must agree.
    hosts = b.find(HOST_RE, "quick chat host", "surfaceOwner", count=None)
    if len({host.id for host, _ in hosts}) != 1:
        raise PatchError(f"quick chat host: expected 1 module, found {sorted({host.id for host, _ in hosts})}")
    if any(ref(b, host, h["bo"]) != ref(b, core, bo) for host, h in hosts):
        raise PatchError("quick chat host: capability atom doesn't match the toggle's")
    disabled = {ref(b, host, h["disabled"]) for host, h in hosts}
    if len(disabled) != 1:
        raise PatchError(f"quick chat host: expected 1 disabled atom, found {sorted(disabled)}")
    table["DISABLED"] = req(*disabled.pop())

    js = r"""var __qcReq=REQUIRE,__qcT,__qcPend=[],__qcCapKey={name:`chatgpt.quick-chat`};/* codex-more-details: port of 26.1002.52244 selected-text Quick Chat */
function __qcN(){return __qcT??=TABLE}
function __qcCan(e){try{return e.get(BO,__qcCapKey).isCapable&&!e.get(DISABLED)}catch{return!1}}
function __qcTrunc(e,t){let L=4e4,R=`\n\n… Codex conversation truncated …\n\n`,Z=`\n\n… selected text shown above …\n\n`;if(e.length<=L)return e;let n=e.indexOf(t);if(n===-1){let r=L-R.length,i=Math.floor(r/2),a=r-i;return`${e.slice(0,i)}${R}${e.slice(-a)}`}let r=n+t.length;return`${e.slice(Math.max(0,n-19983),n)}${Z}${e.slice(r,r+19984)}`}
function __qcBusy(e,t){return e(SUBMITTING,t)||e(SERVERID,t)==null&&e(STREAMING,t)}
async function __qcPrep(e,t,n){let r=t.selectedText.trim();if(r.length===0)return null;let i=__qcTrunc(t.selectedMessageText.trim()||r,r),o=t.workValid?[`The user selected this passage:\n${r}`]:[...await CODEXCONTEXT(e,{threadId:t.sourceConversationId,hostId:e.get(THREADHOST,t.sourceConversationId)}),`The user is referring to this in particular:\n${r}\n\n---\n\nThe selection appears in the following source message. Prioritize this source message over the broader conversation context:\n\n${i}`],a=MODELSETTINGS(e.get,n);if(null==a)return null;return{model:a.slug,thinkingEffort:a.thinkingEffort,userCompletionMessages:BUILDMESSAGES({extraDeveloperInstructions:o,messageMetadata:{is_visually_hidden_from_conversation:!0,targeted_reply:r,targeted_reply_label:t.targetedReplyLabel},prompt:t.prompt})}}
async function __qcStart(e,t){if(!e.get(BO,{name:`chatgpt.quick-chat`}).isCapable)return;let n=e.get(SESSION),i=n?.selectedTextSourceConversationId===t.sourceConversationId?n.conversationId:__qcPend.find(e=>e.sourceConversationId===t.sourceConversationId)?.conversationId??NEWID(),a={conversationId:i,sourceConversationId:t.sourceConversationId};__qcPend=[...__qcPend,a];let o;try{o=await __qcPrep(e,t,i)}finally{__qcPend=__qcPend.filter(e=>e!==a)}if(o==null)return;for(;__qcBusy(e.get,i);)await e.when(({get:e})=>!__qcBusy(e,i));if(t.workValid&&!t.workValid())throw Error("Quick Chat unavailable");if(!e.get(BO,{name:`chatgpt.quick-chat`}).isCapable)return;let s=e.get(SESSION),p={...PENDINGEMPTY,prompt:t.prompt};e.set(SUBMITTING,i,!0),e.set(PENDING,i,p),s?.conversationId===i?e.set(SESSION,{...s,selectedTextSourceConversationId:t.sourceConversationId}):(OPENSESSION(e,{conversationId:i}),e.set(SESSION,{...e.get(SESSION),selectedTextSourceConversationId:t.sourceConversationId})),SHOW(e,!0),__qcReveal(e),MARKSTARTED(e,i);try{await SEND(e,{conversationId:i,model:o.model,prompt:t.prompt,thinkingEffort:o.thinkingEffort,userCompletionMessages:o.userCompletionMessages})}finally{e.get(PENDING,i)===p&&e.set(PENDING,i,PENDINGEMPTY),e.set(SUBMITTING,i,!1)}}
var __qcKeyScopes=[];
function __qcBindKeys(e,n,s){if(n!=null||!s)return;__qcKeyScopes.push(e);window.__qcKeysBound||(window.__qcKeysBound=!0,window.addEventListener(`keydown`,__qcOnKey,!0));return()=>{let t=__qcKeyScopes.lastIndexOf(e);t>=0&&__qcKeyScopes.splice(t,1)}}
function __qcOnKey(t){if(t.repeat||t.code!==`Space`||t.ctrlKey)return;let m=t.metaKey&&t.shiftKey&&!t.altKey,o=t.altKey&&!t.metaKey&&!t.shiftKey;if(!m&&!o)return;let e=__qcKeyScopes[__qcKeyScopes.length-1];if(e==null)return;t.preventDefault(),t.stopPropagation();try{e.get(VISIBLE)&&e.get(SESSION)!=null?CLOSE(e):TOGGLE(e,{})}catch(n){console.error(`[more-details] Quick Chat shortcut failed`,n)}}
function __qcMDRun(e,{selectedText:s,target:l,sourceConversationId:c,intl:I,workValid}){if(c==null)return;let m=I.formatMessage({id:`selectedTextOverlay.quickChatPrompt`,defaultMessage:`Tell me more about this`,description:`Prompt sent in Quick Chat when asking about selected text`}),b=I.formatMessage({id:`chatGptConversation.targetedReply.selectedText`,defaultMessage:`Selected text`,description:`Label shown above a Quick Chat message that replies to text selected in a Codex conversation`}),x=null;try{x=l==null?null:PLAINTEXT(l)}catch{}__qcStart(e,{workValid,isBackgroundSubagentsEnabled:!0,prompt:m,selectedMessageText:x?.plainText??l?.innerText??``,selectedText:s,sourceConversationId:c,targetedReplyLabel:b}).catch(n=>{console.error(`[Composer] selected text Quick Chat failed`,n);try{e.get(TOAST).danger(I.formatMessage({id:`selectedTextOverlay.quickChatError`,defaultMessage:`Failed to start chat`,description:`Toast shown when asking about selected text in chat fails`}),{errorAnalytics:{toastId:`selectedTextOverlay.quickChatError`}})}catch{}})}
"""
    js += DOCK_JS
    # Everything the port calls goes through one table built at module scope, so the port's own locals can't
    # shadow a module name (single letters like `a` are both).
    js = re.sub(r"\b(" + "|".join(sorted(table, key=len, reverse=True)) + r")\b", lambda m: f"(0,__qcN().{m.group(1)})", js)
    js = js.replace("TABLE", "{" + ",".join(f"{k}:{v}" for k, v in table.items()) + "}").replace("REQUIRE", core.require)
    text = b.text(core)
    at = text.index("{") + 1
    b.set_text(core, text[:at] + js + text[at:])
    for name in ("__qcMDRun", "__qcCan", "__qcBindKeys", "__qcUsePane", "__qcUseMarkers"):
        export(b, core, name, name)

    # Register the shortcut while the host is mounted.
    dock = supports_dock(b)
    for host, _ in hosts:
        prelude(b, host, core.id)
        text = b.text(host)
        h = one(HOST_RE, text, "quick chat host")
        args = f"{h['store']},{h['owner']},{h['s']}"
        if dock:
            text = dock_host(text, h["react"], core.id)
            h = one(HOST_RE, text, "quick chat host")
        b.set_text(host, text[:h.end()] + f"(0,{h['react']}.useEffect)(()=>__qcCore()?.__qcBindKeys({args}),[{args}]),"
                   + text[h.end():])
    return core, table


# ---------------------------------------------------- selection overlays

def splice(text, base, edits):
    """Apply edits to text, a match taken at offset base: each is (position or (start, end), inserted text)."""
    for at, insert in sorted(edits, key=lambda x: x[0] if isinstance(x[0], int) else x[0][0], reverse=True):
        start, end = (at, at) if isinstance(at, int) else at
        text = text[:start - base] + insert + text[end - base:]
    return text


# 26.1218 calls useIntl immediately after unpacking the selection menu props.
MENU_INTL_RE = (rf"conversationTerminology:{I},(?:{I}:{I},)*onMoreDetails:{I},"
                rf"(?:{I}:{I},)*resume:({I}),selectedText:{I},selectionRange:{I}\}}={I},"
                rf"{I}=({M})\(\);{I}\[0\]!==\1\?")


def work_toolbar(text):
    """Offer Quick Chat only where the native sidebar action is absent."""
    gate = 'q=W&&P&&null!=H&&null!=Q&&Y?.author.role==="assistant"'
    work = '"tpp"===O&&"chatgpt-thread"===B.value.routeKind&&null==B.value.workSideChat'
    render = ':j=_[12],_[13]!==G'
    markers = ('ChatGptSelectionToolbar', 'moreDetailsEnabled:P,', 'W=h.Z("4290238484")',
               'openChatGptEntitySidePanel', 'shouldBlockExternalEgress:B.get(b.D,E)',
               'onMoreDetails:j', gate, work, render, ';return _[4]!==z')
    if any(text.count(marker) != 1 for marker in markers):
        return text
    # Keep the native memoized handler intact. Check again after any queued turn.
    handler = r"""
    function __workAction(){
      try{
        if(W||!P||null==H||!Q||Y?.author.role!=="assistant"||!(WORK_ROUTE))return;
        const core=__qcCore(),auth=__qcReq("tIwb"),
          account=B.get(auth.chatGptAuthenticatedAccountId$),user=B.get(auth.chatGptAuthenticatedUserId$);
        const valid=()=>!!account&&!!user&&B.value.routeKind==="chatgpt-thread"&&null==B.value.workSideChat&&
          B.get(auth.chatGptAuthenticatedAccountId$)===account&&B.get(auth.chatGptAuthenticatedUserId$)===user&&
          B.get(v.u,E)==="tpp"&&B.get(v.C,E)===H&&B.get(b.D,E)===false&&core?.__qcCan(B);
        if(valid())return selectedText=>{
          if(selectedText===D.selectedText&&selectedText.trim()&&valid())
            core.__qcMDRun(B,{selectedText,intl:K,workValid:valid,sourceConversationId:"work:"+JSON.stringify([account,user,H])});
        };
      }catch{return}
    }
    """.replace('WORK_ROUTE', work)
    return text.replace(';return _[4]!==z', ';' + handler + 'return _[4]!==z').replace(
        render, ':j=_[12],j=j??__workAction(),_[13]!==G')


def patch_work_toolbar(b, core):
    hint = 'chatgpt.selection.moreDetailsTitle'
    b.scan([hint])
    for chunk in b.hits[hint]:
        for mod in b.modules(chunk):
            text = b.text(mod)
            if hint in text:
                updated = work_toolbar(text)
                if updated != text:
                    prelude(b, mod, core.id)
                    b.set_text(mod, work_toolbar(b.text(mod)))


def patch_overlays(b, core):
    hint = "conversationTerminology:"
    b.scan([hint])
    pattern = MENU_INTL_RE if any(re.search(MENU_INTL_RE, b.source(c)) for c in b.hits[hint]) else USE_INTL_RE
    intl = {ref(b, mod, m.group(2)) for mod, m in b.find(pattern, "useIntl in selection menu", hint, count=None)}
    if len(intl) != 1:
        raise PatchError(f"useIntl in selection menu: expected 1 hook, found {sorted(intl)}")
    use_intl = req(*intl.pop())
    for mod, _ in b.find(OUTER_RE, "Codex selection overlay", "canOpenSideChat:", count=None):
        prelude(b, mod, core.id)
        patch_overlay(b, mod, use_intl)


def patch_overlay(b, mod, use_intl):
    # Codex thread overlay: compute an onMoreDetails handler and pass it down. The overlay keeps gaining props and
    # hooks, so its render is matched by structure: a memo check, the inner overlay's props, and the cache stores.
    src = b.text(mod)
    q = one(OUTER_RE, src, "Codex selection overlay")
    t, cache, size, sel, store = q["t"], q["cache"], int(q["size"]), q["sel"], q["store"]
    T, S, A = re.escape(t), re.escape(store), re.escape(sel)
    q_end = src.index("}function ", q.end())
    body = src[q.start():q_end]
    reacts = set(re.findall(r"\(0,([\w$]+)\.useContext\)", body))
    if len(reacts) != 1:
        raise PatchError(f"React namespace: expected 1 name, found {sorted(reacts)}")
    react = reacts.pop()
    thread_id = one(rf"{T}\[(?P<j>\d+)\]!=={S}\?\((?P<d>{I})=(?P<id>{M})\({S}\),{T}\[(?P=j)\]={S},"
                    rf"{T}\[(?P<k>\d+)\]=(?P=d)\):(?P=d)={T}\[(?P=k)\]", body, "thread id")["id"]
    jm = one(rf"(?P<check>(?:{T}\[\d+\]!=={I}\|\|)*{T}\[\d+\]!=={A})\?\((?P<v>{I})=\(0,(?P<jsx>{I})\.jsx\)\("
             rf"(?P<inner>{I}),\{{(?P<props>(?:{I}:{I},)*targetSelector:{A})\}}\),(?P<stores>(?:{T}\[\d+\]={I},)+)"
             rf"{T}\[(?P<vi>\d+)\]=(?P=v)\)", body, "overlay render")
    if "onAddResponseTextAnnotation:" not in jm["props"]:
        raise PatchError("overlay render: inner overlay props not recognized")
    inner = jm["inner"]
    body = body[:jm.start()] + (
        f"{jm['check']}||{t}[{size}]!==__md?({jm['v']}=(0,{jm['jsx']}.jsx)({inner},"
        f"{{onMoreDetails:__md,{jm['props']}}}),"
        f"{jm['stores']}{t}[{size}]=__md,{t}[{jm['vi']}]={jm['v']})"
    ) + body[jm.end():]
    cut = q.end() - q.start()
    body = body[:cut] + (
        f"__qi={use_intl}(),__qc=__qcCore()?.__qcCan({store})??!1,__md=(0,{react}.useMemo)(()=>__qc?(__s,__l)=>"
        f"__qcCore()?.__qcMDRun({store},{{selectedText:__s,target:__l,sourceConversationId:(0,{thread_id})({store}),"
        f"intl:__qi}}):void 0,[{store},__qi,__qc]),"
    ) + body[cut:]
    body = body.replace(f"(0,{cache}.c)({size})", f"(0,{cache}.c)({size + 1})", 1)
    src = src[:q.start()] + body + src[q_end:]

    # Inner overlay: accept onMoreDetails, render even when it's the only action, and hand it to the selection menu.
    e = one(rf"function {re.escape(inner)}\((?P<props>{I})\)\{{let (?:{I},)*(?P<t>{I})=\(0,(?P<cache>{I})\.c\)"
            rf"\((?P<size>\d+)\),\{{(?P<plist>(?:{I}:{I},)*{I}:{I})\}}=(?P=props),(?P<o>{I})={M}\(\);"
            rf"return (?P<nulls>null=={I}(?:&&null=={I})*)\?null:\((?P<check>(?:(?P=t)\[\d+\]!=={I}\|\|)*"
            rf"(?P=t)\[\d+\]!==(?P=o))\?\((?P<s>{I})=", src, "inner overlay")
    t, s, size = e["t"], e["s"], int(e["size"])
    side = one(rf"(?:^|,)onOpenSideChat:({I})(?:,|$)", e["plist"], "inner overlay side chat prop").group(1)
    e_end = src.find("}function ", e.end())
    e_end = len(src) - 1 if e_end < 0 else e_end
    body = src[e.start():e_end]
    target = one(rf"\{{(?:{I}:{I},)*target:({I})(?:,{I}:{I})*\}}={I}", body, "selection target").group(1)
    head = splice(e.group(0), e.start(), [(e.span("size"), str(size + 1)), (e.start("plist"), "onMoreDetails:__md,"),
                                          (e.end("nulls"), "&&null==__md"), (e.end("check"), f"||{t}[{size}]!==__md")])
    body = head + body[len(e.group(0)):]
    T, R, Sv = re.escape(t), re.escape(side), re.escape(s)
    mp = one(rf",onOpenSideChat:{R}\}}\)\}}\)\}},(?P<stores>(?:{T}\[\d+\]={I},)*){T}\[(?P<si>\d+)\]={Sv}\):"
             rf"{Sv}={T}\[(?P=si)\]", body, "inner overlay menu props")
    body = body[:mp.start()] + (
        f",onMoreDetails:null==__md?void 0:__e=>__md(__e,{target}),onOpenSideChat:{side}}})}})}},{mp['stores']}"
        f"{t}[{size}]=__md,{t}[{mp['si']}]={s}):{s}={t}[{mp['si']}]") + body[mp.end():]
    b.set_text(mod, src[:e.start()] + body + src[e_end:])


# ------------------------------------------------------------------ main

def node_check(name, text):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, name.replace(".js", ".mjs"))
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        r = subprocess.run([node_binary(), "--check", p], capture_output=True, text=True)
        if r.returncode != 0:
            raise PatchError(f"syntax check failed for {name}:\n{r.stderr[-2000:]}")
    print(f"  syntax OK: {name}")


def app_version(app):
    with open(os.path.join(app, "Contents/Info.plist"), "rb") as f:
        info = plistlib.load(f)
    return info.get("CFBundleShortVersionString"), info.get("CFBundleVersion")


def webview_asar(app):
    """The asar holding the webview, found as the app finds it: since 26.1123 a webview.asar beside app.asar."""
    resources = os.path.join(app, "Contents/Resources")
    asar = os.path.join(resources, "webview.asar")
    return asar if os.path.isfile(asar) else os.path.join(resources, "app.asar")


def patched_bundles(app):
    with tempfile.TemporaryDirectory() as work:
        b = Bundle(webview_asar(app), work)
        core, table = patch_core(b)
        patch_overlays(b, core)
        patch_work_toolbar(b, core)
        print("  resolved:", ", ".join(f"{k}={v if len(v) < 40 else v[:37] + '...'}" for k, v in sorted(table.items())))
        print("  patched modules:", ", ".join(f"{c}:{m}" for c, m in sorted(b.patched)))
        out = b.output()
    for name, text in out.items():
        node_check(name, text)
    return out


def emit(app, out_dir):
    bundles = patched_bundles(app)
    os.makedirs(out_dir, exist_ok=True)
    for name, text in bundles.items():
        tmp = os.path.join(out_dir, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, os.path.join(out_dir, name))
        print(f"  wrote {name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--app", default=APP)
    ap.add_argument("--emit", metavar="DIR", help="write the patched bundles to DIR")
    args = ap.parse_args()
    short, build_no = app_version(args.app)
    print(f"ChatGPT {short} ({build_no}) at {args.app}")
    try:
        if args.emit:
            emit(args.app, args.emit)
        else:
            ap.print_help()
    except PatchError as e:
        sys.exit(f"error: {e}\nNothing was written.")


if __name__ == "__main__":
    main()
