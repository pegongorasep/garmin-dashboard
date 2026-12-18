// Evaluate a JS expression in the emulator app's WebView over CDP and print the JSON result.
// Usage: node --experimental-websocket scripts/cdp.js '<expression>' [--forward-only]
const { execSync } = require("child_process");
const ADB = process.env.HOME + "/Library/Android/sdk/platform-tools/adb -s emulator-5554";
const sh = (c) => execSync(c, { encoding: "utf8" });
const pid = sh(`${ADB} shell pidof com.ahilallevas.app 2>/dev/null || ${ADB} shell "ps -A | grep -i ahilallevas"`).trim().split(/\s+/).find((x) => /^\d+$/.test(x));
const sockets = sh(`${ADB} shell cat /proc/net/unix`).match(/webview_devtools_remote_\d+/g) || [];
const sock = sockets.find((s) => s.endsWith("_" + pid)) || sockets[0];
sh(`${ADB} forward tcp:9333 localabstract:${sock}`);
(async () => {
  const pages = await (await fetch("http://localhost:9333/json")).json();
  const page = pages.find((p) => p.type === "page") || pages[0];
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let n = 0; const pend = {};
  const call = (method, params = {}) => new Promise((res) => { const id = ++n; pend[id] = res; ws.send(JSON.stringify({ id, method, params })); });
  ws.onmessage = (e) => { const m = JSON.parse(e.data); if (pend[m.id]) pend[m.id](m); };
  ws.onopen = async () => {
    const r = await call("Runtime.evaluate", { expression: process.argv[2], returnByValue: true, awaitPromise: true });
    console.log(JSON.stringify(r.result.result.value ?? r.result, null, 1));
    process.exit(0);
  };
})();
