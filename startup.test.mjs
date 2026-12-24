import test from 'node:test';
import assert from 'node:assert/strict';
import { focusOnStartup } from './startup.mjs';

test('activate once when the desktop window loads, ignoring other tabs and reloads', async () => {
  const calls = [];
  const focus = focusOnStartup(async (method, _, session) => {
    assert.equal(method, 'Page.getFrameTree');
    return { result: { frameTree: { frame: { url: session } } } };
  }, () => calls.push('activate'));
  await focus('https://example.org/index.html');
  await focus('app://-/other.html');
  assert.deepEqual(calls, []);
  const main = 'app://-/index.html?restoreLastRoute=true';
  await Promise.all([focus(main), focus(main)]);
  await focus(main);
  assert.deepEqual(calls, ['activate']);
});

test('do not steal focus if the first window arrives late', async () => {
  let now = 0;
  const focus = focusOnStartup(async () => {
    now = 31000;
    return { result: { frameTree: { frame: { url: 'app://-/index.html' } } } };
  }, () => assert.fail('late activation'), () => now);
  await focus('main');
});
