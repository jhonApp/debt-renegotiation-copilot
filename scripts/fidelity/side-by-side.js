async page => {
  // Puts two screenshots in one page (prototype left, product right) and captures it. run.mjs injects the images.
  const LEFT = /*LEFT*/null;
  const RIGHT = /*RIGHT*/null;
  const DEST = /*DEST*/null;
  const TITLE = /*TITLE*/null;
  await page.setViewportSize({ width: 2000, height: 800 });
  await page.setContent(`<body style="margin:0;background:#fff;font:14px sans-serif"><div style="padding:8px 12px;background:#2b2a28;color:#fff">${TITLE}</div>
    <div style="display:flex;gap:12px;align-items:flex-start;padding:12px;background:#ddd"><img id="l" style="width:48%;border:1px solid #888" src="${LEFT}"><img id="r" style="width:48%;border:1px solid #888" src="${RIGHT}"></div></body>`);
  await page.waitForFunction(() => [...document.images].every((i) => i.complete && i.naturalWidth > 0));
  await page.screenshot({ path: DEST, fullPage: true });
  return { ok: true, dest: DEST };
}
