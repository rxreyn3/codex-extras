// The background launcher doesn't pass foreground focus to its child.
export function focusOnStartup(send, activate, now = Date.now) {
  const deadline = now() + 30000;
  let activated = false;
  return async session => {
    if (activated || now() >= deadline) return;
    const { result } = await send('Page.getFrameTree', {}, session);
    const url = result?.frameTree?.frame?.url;
    if (activated || now() >= deadline || url?.split(/[?#]/)[0] !== 'app://-/index.html') return;
    activated = true;
    activate();
  };
}
