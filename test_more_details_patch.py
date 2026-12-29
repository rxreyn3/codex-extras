import os
import re
import unittest

from more_details_patch import SUBMIT_RE


@unittest.skipUnless(os.environ.get("CODEX_EXTRAS_TEST_APP"),
                     "set CODEX_EXTRAS_TEST_APP to check an installed desktop build")
class InstalledAppTest(unittest.TestCase):
    def test_full_feature_patch(self):
        from more_details_patch import patched_bundles

        # A successful dry run alone can miss optional features that fall back
        # silently when the app changes. Check the full-feature patch too.
        bundles = patched_bundles(os.environ["CODEX_EXTRAS_TEST_APP"])
        source = "\n".join(bundles.values())
        self.assertIn("function __workAction()", source)
        self.assertIn("onMoreDetails:null==__md?void 0:", source)
        hosts = source.count("?.__qcBindKeys(")
        self.assertGreater(hosts, 0)
        self.assertEqual(source.count(".__qcUsePane("), hosts)
        self.assertEqual(source.count(".__qcUseMarkers("), hosts)


class SubmitHelperTest(unittest.TestCase):
    def match(self, lookup):
        submit = (
            lookup + 'e.set(r.M,n,!0);try{let h=k??e.get(r.y,n),'
            'D=null==T||0===A.trim().length?void 0:p.L({messageMetadata:a,'
            'extraDeveloperInstructions:b,oneTurnDeveloperInstructions:o,prompt:A,'
            'systemHints:h,targetedReply:P}),q=await p.submitChatGPTCompletion(e,{conversationId:n,'
        )
        return re.search(SUBMIT_RE, submit)

    def test_direct_model_lookup(self):
        match = self.match('let U=e.get(r.L,n),j=void 0;')
        self.assertEqual(match.group('model','resolver'), ('r.L', None))

    def test_guarded_model_lookup(self):
        match = self.match('let U=r.Y(e.get,n);if(null==U)return!1;let j=void 0;')
        self.assertEqual(match.group('model','resolver'), (None, 'r.Y'))
        self.assertIsNone(self.match('let U=r.Y(e.get,n);if(null==X)return!1;let j=void 0;'))
        self.assertIsNone(self.match('let U=r.Y(e.get,x);if(null==U)return!1;let j=void 0;'))


class QuickChatTabTest(unittest.TestCase):
    def test_main_chat_switch(self):
        import subprocess
        from more_details_patch import DOCK_JS

        subprocess.run(["node", "-"], check=True, text=True, input=DOCK_JS + r"""
const assert = require("node:assert/strict");
const SESSION = {}, session = {conversationId:"quick", draft:"keep me"};
const app = {get: () => session};
const document = {createElement: () => ({})};
let hidden = 0, shown = 0;
const SHOW = target => {assert.equal(target, app); shown++};
const CLOSE = target => {assert.equal(target, app); hidden++};
const owner = {current:null};
const React = {
  useRef: () => owner, useState: () => [null], useMemo: () => null,
  useLayoutEffect: run => run()
};
const render = (key, enabled=true) => __qcUsePane(React, {}, {}, app, enabled, key);
render("local:a");
render("local:a");
assert.equal(hidden, 0);
render("local:b");
assert.equal(hidden, 1);
render("local:b", false);
render("work:a", false);
assert.equal(shown, 0);
render("local:a", false);
assert.equal(shown, 1);
render("local:a");
render("local:a", false); // explicit close
render("local:b", false);
render("local:a", false);
assert.equal(shown, 1);
render("work:a");
render("work:b");
assert.equal(hidden, 2);
assert.equal(session.draft, "keep me");
render("work:b", false);
session.conversationId = "replacement";
render("work:a", false);
assert.equal(shown, 1);
render("local:a");
assert.equal(hidden, 2);
""")

    def test_tab_lifecycle(self):
        import subprocess
        from more_details_patch import DOCK_JS

        subprocess.run(["node", "-"], check=True, text=True, input=DOCK_JS + r"""
const assert = require("node:assert/strict");
const document = {createElement: () => ({})};
const SESSION = {}, app = {get: () => SESSION}, thread = {get: () => SESSION};
const other = {tabId: "wallpapers"};
let tabs = [other], active = other, closed = 0, failed = 0;
const scope = {get: key => key === "tabs" ? tabs : active};
const panel = {
  tabs$: "tabs", activeTab$: "active",
  openTab(scope, type, options) {
    assert.equal(options.preserveExistingTabs, true);
    active = {...options, tabType: type, tabId: options.id};
    tabs.push(active);
  },
  activateTab(scope, id) {active = tabs.find(t => t.tabId === id)},
  closeTab(scope, id) {
    const target = tabs.find(t => t.tabId === id);
    tabs = tabs.filter(t => t !== target);
    target.onClose();
  }
};
const mount = () => {
  const dock = __qcDock({}, panel, scope, app, () => closed++);
  assert.ok(dock.body.className.split(" ").includes("codex-extras-quick-chat"));
  return dock.mount(() => failed++);
};
let cleanup = mount();
const chat = active;
assert.equal(chat.title, "Quick Chat");
active = other;
__qcReveal({get: () => ({})});
assert.equal(active, other);
__qcReveal(thread);
assert.equal(active, chat);
assert.deepEqual(tabs, [other, chat]);
panel.closeTab(scope, chat.tabId);
cleanup();
assert.equal(closed, 1);
cleanup = mount();
cleanup();
assert.equal(closed, 1);
assert.deepEqual(tabs, [other]);
cleanup = mount();
active.onRenderError();
cleanup();
assert.deepEqual(tabs, [other]);
assert.equal(failed, 1);
panel.openTab = () => {};
mount();
assert.equal(failed, 2);
assert.equal(closed, 1);
assert.equal(__qcDocks.size, 0);
""")


class FloatingHostTest(unittest.TestCase):
    host = (
        'function host(e){n("yA04"),n("K9HU"),n("HDKH"),n("KQsa");'
        'let {paneBody:m}=e,b=l.g(N.G),y=T.d(),x=l.y(z.k),w=l.y(O),C=l.y(v.t),'
        'A=l.y($),D=A.isPage||A.isPreview,R=!C&&!A.hiddenForPageContent,'
        'V=l.y(A.isPage&&void 0===m?k.J:m);A.isPage?void 0===V||R||(V=null):V=void 0;'
        'return {"data-quick-chat-host":!0,hidden:C,inert:!R,'
        'style:{visibility:A.hiddenForPageContent?"hidden":void 0},paneBody:V}}'
    )

    def test_only_docked_shell_disappears(self):
        import subprocess
        from more_details_patch import dock_host

        patched = dock_host(self.host, 'React', 'etAd')
        subprocess.run(["node", "-"], check=True, text=True, input=patched + r"""
const assert=require("node:assert/strict");
const routes={o:"local:a",H:null};
const n=()=>({}),__qcReq=id=>id==="RSFt"?routes:n(),l={g:n,y:x=>x},N={},T={d:n},O=false,v={},React={};
let key;
const $={hasSession:true},pane={},z={k:true,__qcUseMarkers:()=>{},__qcUsePane:(...args)=>{key=args[5];return pane}};
const docked=host({});
assert.equal(key,"local:a");
routes.o=null;
routes.H="a";
host({});
assert.equal(key,"work:a");
assert.equal(docked.paneBody,pane);
assert.equal(docked.style.display,"none");
assert.equal(docked.inert,true);
z.__qcUsePane=()=>undefined;
const floating=host({});
assert.equal(floating.style.display,undefined);
assert.equal(floating.inert,false);
$.hiddenForPageContent=true;
assert.equal(host({}).style.visibility,"hidden");
assert.equal(host({}).inert,true);
""")

    def test_unknown_shell_keeps_original_overlay(self):
        from more_details_patch import dock_host

        changed = self.host.replace("data-quick-chat-host", "different-host")
        self.assertEqual(dock_host(changed, 'React', 'etAd'), changed)


class WorkToolbarTest(unittest.TestCase):
    def test_selection_and_scope(self):
        import subprocess
        from more_details_patch import work_toolbar

        fixture = """
        /* ChatGptSelectionToolbar moreDetailsEnabled:P, W=h.Z("4290238484")
        "tpp"===O&&"chatgpt-thread"===B.value.routeKind&&null==B.value.workSideChat
        openChatGptEntitySidePanel shouldBlockExternalEgress:B.get(b.D,E) */
        function menu(W=false,P=true,Q={},Y={author:{role:"assistant"}}){
          let O=state.type,H=state.id,E="thread",K={},D={selectedText:"red sunsets"},
            q=W&&P&&null!=H&&null!=Q&&Y?.author.role==="assistant",
            _=[],z,G,j;return _[4]!==z||q?j=native:j=_[12],_[13]!==G,{onMoreDetails:j}
        }
        """
        changed = fixture.replace('_[12]', '_[99]')
        self.assertEqual(work_toolbar(changed), changed)
        subprocess.run(["node", "-"], check=True, text=True, input=work_toolbar(fixture) + r"""
const assert=require("node:assert/strict"), v={u:"type",C:"id"},b={D:"blocked"};
const state={account:"a",user:"u",type:"tpp",id:"id",blocked:false,capable:true};
const B={value:{routeKind:"chatgpt-thread"},get:key=>state[key]};
const native=()=>{}, calls=[];
const __qcReq=()=>({chatGptAuthenticatedAccountId$:"account",chatGptAuthenticatedUserId$:"user"});
const __qcCore=()=>({__qcCan:()=>state.capable,__qcMDRun:(scope,p)=>calls.push(p)});
assert.equal(menu(true).onMoreDetails,native);
for(const m of [menu(false,false),menu(false,true,null),menu(false,true,{}, {author:{role:"user"}})])
  assert.equal(m.onMoreDetails,undefined);
const run=menu().onMoreDetails;
run("red sunsets");
assert.equal(calls[0].selectedText,"red sunsets");
assert.equal(calls[0].target,undefined);
run("unrelated");
for(const [obj,key,value] of [[state,"account","other"],[state,"user","other"],
  [state,"id","other"],[state,"blocked",true],[state,"blocked",undefined],
  [state,"capable",false],[state,"type","personal"],[B.value,"workSideChat",{}],
  [B.value,"routeKind","other"]]){
  const old=obj[key];obj[key]=value;
  assert.equal(calls[0].workValid(),false);
  run("red sunsets");
  obj[key]=old;
}
assert.equal(calls.length,1);
""")
