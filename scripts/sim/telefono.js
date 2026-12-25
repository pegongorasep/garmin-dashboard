// One simulated phone per persona: a headless Chrome (390x844, scale 2, mobile, touch, es-MX, light) driven over the DevTools protocol.
// Every command is a short CLI call that prints JSON:  node scripts/sim/telefono.js <command> <persona> [args]
// The first call for a persona starts a small daemon (and its Chrome); later calls reuse it, so cookies and the page survive.
// Commands: abrir ver tocar escribir tecla desplazar atras subir-foto esperar rafaga consola portapapeles pegar dialogo cerrar cerrar-todos
const fs = require("fs");
const path = require("path");
const http = require("http");
const { spawn } = require("child_process");

const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const BASE_DEFAULT = "/private/tmp/claude-501/s/483009868295/scratchpad/sim";
const USER_AGENT =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";
const VIEWPORT = { width: Number(process.env.SIM_ANCHO) || 390, height: 844 };   // SIM_ANCHO=360 opens the phone narrower
const COMMAND_TIMEOUT_MS = 60000;
const CDP_TIMEOUT_MS = 20000;
const IDLE_QUIET_MS = 500;
const IDLE_MAX_MS = 15000;
const STUCK_REQUEST_MS = 8000;
const SETTLE_MS = 900;   // number counters (km, percent) count up in JS for about a second
const CLIPBOARD_BINDING = "__simClip";
// Installed on every new document: records what the page copies or shares (a headless phone has no visible clipboard).
const CLIPBOARD_HOOK = `(() => {
  if (window.__simClipHook) { return; }
  window.__simClipHook = true;
  const record = (via, text) => {
    const payload = JSON.stringify({ via, texto: String(text === undefined ? "" : text) });
    try { window.${CLIPBOARD_BINDING}(payload); } catch (e) { /* no binding */ }
  };
  const selected = () => {
    const el = document.activeElement;
    const hasRange = el && typeof el.value === "string" && el.selectionEnd > el.selectionStart;
    if (hasRange) {
      return el.value.slice(el.selectionStart, el.selectionEnd);
    }
    return String(window.getSelection());
  };
  const clipboard = navigator.clipboard || {};
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: {
    writeText: (text) => { record("navigator.clipboard.writeText", text); return Promise.resolve(); },
    readText: () => Promise.resolve(window.__simLast || ""),
    read: clipboard.read ? clipboard.read.bind(clipboard) : undefined,
    // ClipboardItem values may be promises of Blobs (the invitation link is copied this way): record the plain text.
    write: (items) => {
      const first = items && items[0];
      const plain = first && first.getType ? first.getType("text/plain") : Promise.reject(new Error("no text"));
      return Promise.resolve(plain).then((blob) => blob.text()).then((text) => { record("navigator.clipboard.write", text); });
    },
  } });
  const realExec = document.execCommand.bind(document);
  document.execCommand = (name, ...rest) => {
    const action = String(name).toLowerCase();
    if (action === "copy" || action === "cut") { record("document.execCommand", selected()); }
    return realExec(name, ...rest);
  };
  navigator.share = (data) => {
    const parts = [data && data.title, data && data.text, data && data.url].filter(Boolean);
    record("navigator.share", parts.join("\\n"));
    return Promise.resolve();
  };
  navigator.canShare = () => true;
})()`;
const NODE_FLAGS = ["--experimental-websocket", "--no-warnings"];
const HELP = "Uso: node --experimental-websocket scripts/sim/telefono.js <comando> <persona> [argumentos]\n" +
  "  abrir <persona> <url-o-ruta>      ver <persona> [--todo]      tocar <persona> <id|texto>\n" +
  "  escribir <persona> <id|etiqueta> <texto>      tecla <persona> Enter      desplazar <persona> arriba|abajo|<px>\n" +
  "  rafaga <persona> <ms> <n> [id|texto]   (n capturas sin esperar quietud: pasos de un baile)\n  atras <persona>      subir-foto <persona> <id> <archivo>      esperar <persona> <ms>\n" +
  "  consola <persona>      portapapeles <persona>      pegar <persona> <id|etiqueta>\n" +
  "  dialogo <persona> aceptar|cancelar   (cómo contestar el PRÓXIMO «¿Seguro?» del navegador; por defecto se acepta)\n" +
  "  cerrar <persona>      cerrar-todos";

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function runDir() {
  if (process.env.SIM_RUN) {
    return process.env.SIM_RUN.includes("/") ? process.env.SIM_RUN : path.join(process.env.SIM_BASE || BASE_DEFAULT, process.env.SIM_RUN);
  }
  const pointer = path.join(process.env.SIM_BASE || BASE_DEFAULT, "ACTUAL");
  if (!fs.existsSync(pointer)) {
    throw new Error("No hay corrida activa: arranca el servidor (scripts/sim/servidor.py iniciar).");
  }
  return fs.readFileSync(pointer, "utf8").trim();
}

function phoneDir(run, persona) {
  return path.join(run, "telefonos", persona.replace(/[^a-zA-Z0-9_-]/g, "_"));
}

function readJson(file) {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (error) {
    return null;
  }
}

function alive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    return false;
  }
}

// ── client side ──

async function callDaemon(info, command, args) {
  const response = await fetch(`http://127.0.0.1:${info.port}/`, {
    method: "POST",
    body: JSON.stringify({ command, args }),
    signal: AbortSignal.timeout(COMMAND_TIMEOUT_MS + 15000),
  });
  return response.json();
}

async function ensureDaemon(run, persona) {
  const dir = phoneDir(run, persona);
  const file = path.join(dir, "daemon.json");
  const info = readJson(file);
  if (info && alive(info.pid)) {
    return info;
  }
  fs.mkdirSync(dir, { recursive: true });
  fs.rmSync(file, { force: true });
  const log = fs.openSync(path.join(dir, "daemon.log"), "a");
  const child = spawn(process.execPath, [...NODE_FLAGS, __filename, "_daemon", run, persona], {
    detached: true,
    stdio: ["ignore", log, log],
  });
  child.unref();
  for (let i = 0; i < 120; i += 1) {
    await sleep(250);
    const started = readJson(file);
    if (started && alive(started.pid)) {
      return started;
    }
  }
  throw new Error(`El teléfono de ${persona} no arrancó; mira ${path.join(dir, "daemon.log")}`);
}

async function closeOne(run, persona) {
  const info = readJson(path.join(phoneDir(run, persona), "daemon.json"));
  if (!info || !alive(info.pid)) {
    return { ok: true, nota: `${persona}: ya estaba cerrado` };
  }
  try {
    await callDaemon(info, "cerrar", []);
  } catch (error) {
    process.kill(info.pid, "SIGKILL");
  }
  for (let i = 0; i < 40 && alive(info.pid); i += 1) {
    await sleep(125);
  }
  fs.rmSync(path.join(phoneDir(run, persona), "daemon.json"), { force: true });
  return { ok: true, nota: `${persona}: cerrado` };
}

async function client(argv) {
  const [command, persona, ...args] = argv;
  if (!command || command === "ayuda" || command === "--help") {
    return { ok: true, ayuda: HELP };
  }
  const run = runDir();
  if (command === "cerrar-todos") {
    const base = path.join(run, "telefonos");
    const names = fs.existsSync(base) ? fs.readdirSync(base) : [];
    return { ok: true, resultados: await Promise.all(names.map((name) => closeOne(run, name))) };
  }
  if (!persona) {
    return { ok: false, error: "Falta la persona.\n" + HELP };
  }
  if (command === "cerrar") {
    return closeOne(run, persona);
  }
  const info = await ensureDaemon(run, persona);
  if (["portapapeles", "pegar"].includes(command) && !info.gancho) {
    const note = (reopen) => `Este teléfono se abrió sin captura de portapapeles: ${reopen}.`;
    const reopen = `cerrar ${persona}, luego abrir ${persona} <ruta> (la sesión y las cookies se conservan)`;
    const saved = readJson(path.join(phoneDir(run, persona), "portapapeles.json"));
    if (command === "portapapeles") {
      return { ok: true, texto: saved ? saved.ultimo.texto : null, nota: note(reopen) };
    }
    return { ok: false, error: note(reopen) };
  }
  return callDaemon(info, command, args);
}

// ── daemon side ──

class Cdp {
  constructor(url) {
    this.url = url;
    this.nextId = 0;
    this.pending = new Map();
    this.listeners = [];
  }

  connect() {
    return new Promise((resolve, reject) => {
      this.socket = new WebSocket(this.url);
      this.socket.onopen = () => resolve();
      this.socket.onerror = () => reject(new Error("No se pudo conectar a Chrome (CDP)."));
      this.socket.onmessage = (event) => this.onMessage(JSON.parse(event.data));
    });
  }

  onMessage(message) {
    if (message.id && this.pending.has(message.id)) {
      const { resolve, reject, timer } = this.pending.get(message.id);
      clearTimeout(timer);
      this.pending.delete(message.id);
      return message.error ? reject(new Error(`${message.error.message}`)) : resolve(message.result);
    }
    for (const listener of this.listeners) {
      listener(message.method, message.params);
    }
    return undefined;
  }

  on(listener) {
    this.listeners.push(listener);
  }

  send(method, params = {}) {
    return new Promise((resolve, reject) => {
      this.nextId += 1;
      const id = this.nextId;
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`CDP ${method}: sin respuesta en ${CDP_TIMEOUT_MS} ms`));
      }, CDP_TIMEOUT_MS);
      this.pending.set(id, { resolve, reject, timer });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }
}

class Phone {
  constructor(run, persona) {
    this.run = run;
    this.persona = persona;
    this.dir = phoneDir(run, persona);
    this.shots = path.join(run, "capturas", persona.replace(/[^a-zA-Z0-9_-]/g, "_"));
    this.inflight = new Map();
    this.findings = [];
    this.dialogs = [];
    this.nextConfirmAnswer = true;
    this.clockScriptId = null;
    this.clockOffset = null;
    this.port = Number(fs.readFileSync(path.join(run, "puerto"), "utf8"));
  }

  async start() {
    fs.mkdirSync(this.shots, { recursive: true });
    const profile = path.join(this.dir, "perfil");
    fs.rmSync(path.join(profile, "DevToolsActivePort"), { force: true });
    this.chrome = spawn(CHROME, [
      "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
      "--no-default-browser-check", "--lang=es-MX", "--disable-extensions", "--mute-audio",
      "--disable-features=Translate,MediaRouter", `--window-size=${VIEWPORT.width},${VIEWPORT.height}`, "about:blank",
    ], { stdio: "ignore" });
    this.chrome.on("exit", () => process.exit(0));
    const portFile = path.join(profile, "DevToolsActivePort");
    let debugPort = null;
    for (let i = 0; i < 100 && !debugPort; i += 1) {
      await sleep(200);
      if (fs.existsSync(portFile)) {
        debugPort = fs.readFileSync(portFile, "utf8").split("\n")[0];
      }
    }
    if (!debugPort) {
      throw new Error("Chrome no abrió el puerto de DevTools.");
    }
    const targets = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
    const page = targets.find((target) => target.type === "page");
    this.cdp = new Cdp(page.webSocketDebuggerUrl);
    await this.cdp.connect();
    this.cdp.on((method, params) => this.onEvent(method, params));
    await this.setup();
  }

  async setup() {
    const zone = readJson(path.join(this.run, "reloj.json")).zona || "America/Merida";
    for (const domain of ["Page", "Runtime", "Network", "Log"]) {
      await this.cdp.send(`${domain}.enable`);
    }
    await this.cdp.send("Emulation.setDeviceMetricsOverride", {
      width: VIEWPORT.width, height: VIEWPORT.height, deviceScaleFactor: 2, mobile: true,
    });
    await this.cdp.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    await this.cdp.send("Emulation.setUserAgentOverride", {
      userAgent: USER_AGENT, acceptLanguage: "es-MX,es;q=0.9", platform: "Linux armv81",
    });
    await this.cdp.send("Emulation.setLocaleOverride", { locale: "es-MX" });
    await this.cdp.send("Emulation.setTimezoneOverride", { timezoneId: zone });
    await this.cdp.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });
    await this.installClipboardHook();
  }

  async installClipboardHook() {
    try {
      await this.cdp.send("Browser.grantPermissions", { permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"] });
    } catch (error) {
      // Some Chrome builds refuse this over a page connection; the hook below resolves the promise anyway.
    }
    await this.cdp.send("Runtime.addBinding", { name: CLIPBOARD_BINDING });
    await this.cdp.send("Page.addScriptToEvaluateOnNewDocument", { source: CLIPBOARD_HOOK });
    await this.cdp.send("Runtime.evaluate", { expression: CLIPBOARD_HOOK });
  }

  recordClipboard(payload) {
    const entry = { ...JSON.parse(payload), en: new Date().toISOString() };
    const file = path.join(this.dir, "portapapeles.json");
    const history = (readJson(file) || { historial: [] }).historial;
    history.push(entry);
    fs.writeFileSync(file, JSON.stringify({ ultimo: entry, historial: history.slice(-20) }, null, 1));
  }

  onEvent(method, params) {
    if (method === "Runtime.bindingCalled" && params.name === CLIPBOARD_BINDING) {
      this.recordClipboard(params.payload);
    } else if (method === "Page.javascriptDialogOpening") {
      this.answerDialog(params);
    } else if (method === "Network.requestWillBeSent") {
      this.inflight.set(params.requestId, { at: Date.now(), url: params.request.url, method: params.request.method, type: params.type });
    } else if (method === "Network.responseReceived") {
      this.onResponse(params);
    } else if (method === "Network.loadingFinished") {
      this.inflight.delete(params.requestId);
    } else if (method === "Network.loadingFailed") {
      this.onFailed(params);
    } else if (method === "Runtime.exceptionThrown") {
      const detail = params.exceptionDetails;
      const text = (detail.exception && (detail.exception.description || detail.exception.value)) || detail.text;
      this.findings.push({ tipo: "excepción JS", texto: String(text).slice(0, 400), url: detail.url, linea: detail.lineNumber });
    } else if (method === "Runtime.consoleAPICalled" && params.type === "error") {
      const text = params.args.map((arg) => arg.value !== undefined ? arg.value : arg.description).join(" ");
      this.findings.push({ tipo: "console.error", texto: String(text).slice(0, 400) });
    } else if (method === "Log.entryAdded" && params.entry.level === "error") {
      if (!/Failed to load resource/.test(params.entry.text)) {
        this.findings.push({ tipo: "log", texto: params.entry.text.slice(0, 400), url: params.entry.url });
      }
    }
  }

  // A native confirm/alert/prompt blocks the page until answered: answer at once, like a person tapping a button.
  answerDialog(params) {
    const kind = params.type;
    let accept = kind !== "alert";
    if (kind === "confirm") {
      accept = this.nextConfirmAnswer;
      this.nextConfirmAnswer = true;
    }
    const answer = kind === "alert" ? "descartado" : (accept ? "aceptado" : "cancelado");
    this.dialogs.push({ tipo: kind, mensaje: String(params.message || "").slice(0, 400), respuesta: answer });
    const reply = { accept };
    if (kind === "prompt") {
      reply.promptText = params.defaultPrompt || "";
    }
    this.cdp.send("Page.handleJavaScriptDialog", reply).catch(() => {});
  }

  cmdDialogo([choice]) {
    if (!["aceptar", "cancelar"].includes(choice)) {
      return { ok: false, error: "Uso: dialogo <persona> aceptar|cancelar" };
    }
    this.nextConfirmAnswer = choice === "aceptar";
    return { ok: true, nota: `El próximo «¿Seguro?» del navegador se va a ${choice}; después se acepta otra vez.` };
  }

  onResponse(params) {
    const request = this.inflight.get(params.requestId) || {};
    if (params.response.status >= 400 && !/favicon/.test(params.response.url)) {
      this.findings.push({
        tipo: "http",
        estado: params.response.status,
        metodo: request.method,
        url: params.response.url.replace(/^http:\/\/127\.0\.0\.1:\d+/, ""),
      });
    }
  }

  onFailed(params) {
    const request = this.inflight.get(params.requestId) || {};
    this.inflight.delete(params.requestId);
    if (!params.canceled && !/favicon/.test(request.url || "")) {
      this.findings.push({ tipo: "red", error: params.errorText, metodo: request.method, url: (request.url || "").slice(0, 200) });
    }
  }

  // The page sees the simulated date: `Date` is shifted by (sim now - real now), re-applied on every new document.
  async syncClock() {
    const clock = readJson(path.join(this.run, "reloj.json"));
    let simNow = Date.parse(clock.utc);
    if (clock.corre !== false) {
      simNow += Date.now() - clock.real * 1000;
    }
    const offset = Math.round(simNow - Date.now());
    if (this.clockOffset !== null && Math.abs(offset - this.clockOffset) < 2000) {
      return;
    }
    const source = `(() => {
      if (window.__simOffset !== undefined) { window.__simOffset = ${offset}; return; }
      window.__simOffset = ${offset};
      const RealDate = Date;
      const shifted = () => RealDate.now() + window.__simOffset;
      window.Date = new Proxy(RealDate, {
        construct: (target, args, newTarget) => Reflect.construct(target, args.length ? args : [shifted()], newTarget),
        apply: () => new RealDate(shifted()).toString(),
        get: (target, key) => (key === "now" ? shifted : Reflect.get(target, key)),
      });
    })()`;
    if (this.clockScriptId) {
      await this.cdp.send("Page.removeScriptToEvaluateOnNewDocument", { identifier: this.clockScriptId });
    }
    const added = await this.cdp.send("Page.addScriptToEvaluateOnNewDocument", { source });
    this.clockScriptId = added.identifier;
    this.clockOffset = offset;
    await this.cdp.send("Runtime.evaluate", { expression: source });
  }

  async evaluate(expression, extra = {}) {
    const result = await this.cdp.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true, ...extra });
    if (result.exceptionDetails) {
      const detail = result.exceptionDetails;
      throw new Error("Error en la página: " + ((detail.exception && detail.exception.description) || detail.text));
    }
    return result.result.value;
  }

  page(options) {
    const source = fs.readFileSync(path.join(__dirname, "telefono_pagina.js"), "utf8");
    return this.evaluate(`(${source})(${JSON.stringify(options)})`);
  }

  async isLoading() {
    return this.evaluate(`(() => {
      const loader = document.getElementById("carga");
      const loaderShown = loader && getComputedStyle(loader).display !== "none" && loader.getBoundingClientRect().height > 0;
      return document.readyState !== "complete" || document.body.classList.contains("cargando-app") || Boolean(loaderShown);
    })()`).catch(() => true);
  }

  // Idle = no request pending for 500 ms in a row and the loader gone. Long-stuck requests (>8 s) do not count.
  async waitIdle(maxMs = IDLE_MAX_MS) {
    const started = Date.now();
    let quietSince = null;
    while (Date.now() - started < maxMs) {
      const now = Date.now();
      const waiting = (r) => now - r.at < STUCK_REQUEST_MS && !["WebSocket", "EventSource"].includes(r.type);
      const busy = [...this.inflight.values()].filter(waiting);
      const loading = busy.length === 0 ? await this.isLoading() : true;
      if (busy.length || loading) {
        quietSince = null;
      } else if (quietSince === null) {
        quietSince = now;
      } else if (now - quietSince >= IDLE_QUIET_MS) {
        await this.waitAnimations();
        await sleep(SETTLE_MS);
        return true;
      }
      await sleep(100);
    }
    return false;
  }

  // Fade-ins and slide-ins: a screen read while they run would show half the page (opacity 0 hides text).
  async waitAnimations(maxMs = 2000) {
    const started = Date.now();
    const running = `document.getAnimations().some((a) => a.playState === "running"
      && Number.isFinite(a.effect.getComputedTiming().endTime))`;
    while (Date.now() - started < maxMs && (await this.evaluate(running).catch(() => false))) {
      await sleep(100);
    }
  }

  async screenshot(label) {
    const files = fs.readdirSync(this.shots).filter((name) => name.endsWith(".png"));
    const clock = readJson(path.join(this.run, "reloj.json"));
    const day = (clock.local || "").slice(0, 10);
    const file = path.join(this.shots, `${String(files.length + 1).padStart(3, "0")}_${day}_${label}.png`);
    const shot = await this.cdp.send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(file, Buffer.from(shot.data, "base64"));
    return file;
  }

  async view(label, todo = false) {
    const idle = await this.waitIdle();
    const screen = await this.page({ accion: "ver", todo });
    screen.captura = await this.screenshot(label);
    screen.inactivo = idle ? true : "la app seguía cargando tras 15 s";
    screen.consola_pendiente = this.findings.length;
    return { ok: true, ...screen };
  }

  async find(options) {
    const found = await this.page({ accion: "buscar", ...options });
    if (!found.ok) {
      return found;
    }
    if (found.desplazado) {
      await sleep(250);
      return this.page({ accion: "buscar", ...options, sinDesplazar: true });
    }
    return found;
  }

  async touch(x, y) {
    await this.cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y }] });
    await sleep(70);
    await this.cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  }

  navigationUrl(target) {
    if (/^https?:\/\//.test(target)) {
      if (!target.startsWith(`http://127.0.0.1:${this.port}`)) {
        throw new Error("Solo se puede abrir la app de la simulación (127.0.0.1).");
      }
      return target;
    }
    return `http://127.0.0.1:${this.port}` + (target.startsWith("/") ? target : "/" + target);
  }

  async cmdAbrir([target]) {
    if (!target) {
      throw new Error("Falta la ruta: abrir <persona> <url-o-ruta>");
    }
    await this.syncClock();
    const url = target.startsWith("#") ? `http://127.0.0.1:${this.port}/${target}` : this.navigationUrl(target);
    const here = await this.evaluate("location.href").catch(() => "");
    if (here.split("#")[0] === url.split("#")[0] && url.includes("#")) {
      await this.evaluate(`location.hash = ${JSON.stringify(url.split("#")[1])}`);
    } else {
      await this.cdp.send("Page.navigate", { url });
      await sleep(400);
    }
    return this.view("abrir");
  }

  async cmdVer(args) {
    await this.syncClock();
    return this.view("ver", args.includes("--todo"));
  }

  async cmdTocar([query]) {
    if (!query) {
      throw new Error("Falta qué tocar: tocar <persona> <id|texto>");
    }
    await this.syncClock();
    const options = /^t\d+$/.test(query) ? { id: query } : { texto: query };
    const found = await this.find(options);
    if (!found.ok) {
      return found;
    }
    await this.touch(found.x, found.y);
    const screen = await this.view("tocar");
    return { ...screen, tocado: { id: found.id, nombre: found.nombre } };
  }

  async cmdEscribir([query, ...rest]) {
    const text = rest.join(" ");
    if (!query) {
      throw new Error("Uso: escribir <persona> <id|etiqueta> <texto>");
    }
    const options = /^t\d+$/.test(query) ? { id: query } : { texto: query, campo: true };
    const found = await this.find(options);
    if (!found.ok) {
      return found;
    }
    const field = found.campo;
    if (field.tag === "select") {
      return this.chooseOption(found, text);
    }
    if (["checkbox", "radio", "file", "button", "submit"].includes(field.type)) {
      return { ok: false, error: `«${found.nombre}» no es un campo de texto (${field.type}): usa tocar.` };
    }
    await this.touch(found.x, found.y);
    await sleep(150);
    if (["date", "time", "datetime-local", "month", "week", "range", "color"].includes(field.type)) {
      await this.setValueDirectly(found.id, text);
    } else {
      await this.evaluate("document.activeElement && document.activeElement.select && document.activeElement.select()");
      await this.cdp.send("Input.insertText", { text });
    }
    const screen = await this.view("escribir");
    return { ...screen, escrito: { id: found.id, nombre: found.nombre, texto: text } };
  }

  async cmdPortapapeles() {
    const saved = readJson(path.join(this.dir, "portapapeles.json"));
    if (!saved) {
      return { ok: true, texto: null, nota: "Nada copiado todavía." };
    }
    return { ok: true, texto: saved.ultimo.texto, via: saved.ultimo.via, en: saved.ultimo.en, copiados: saved.historial.length };
  }

  async cmdPegar([query]) {
    if (!query) {
      throw new Error("Uso: pegar <persona> <id|etiqueta>");
    }
    const saved = readJson(path.join(this.dir, "portapapeles.json"));
    if (!saved) {
      return { ok: false, error: "No hay nada copiado todavía: toca primero un botón de copiar." };
    }
    return this.cmdEscribir([query, saved.ultimo.texto]);
  }

  async setValueDirectly(id, text) {
    await this.evaluate(`(() => {
      const el = window.__simTargets[${JSON.stringify(id)}];
      const control = el.tagName === "LABEL" ? el.control : el;
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
      setter.call(control, ${JSON.stringify(text)});
      control.dispatchEvent(new Event("input", { bubbles: true }));
      control.dispatchEvent(new Event("change", { bubbles: true }));
    })()`);
  }

  async chooseOption(found, text) {
    const chosen = await this.evaluate(`(() => {
      const select = window.__simTargets[${JSON.stringify(found.id)}];
      const wanted = ${JSON.stringify(text)}.trim().toLowerCase();
      const options = [...select.options];
      const option = options.find((o) => o.textContent.trim().toLowerCase() === wanted || o.value.toLowerCase() === wanted)
        || options.find((o) => o.textContent.toLowerCase().includes(wanted));
      if (!option) { return { error: options.map((o) => o.textContent.trim()).join(" | ") }; }
      select.value = option.value;
      select.dispatchEvent(new Event("input", { bubbles: true }));
      select.dispatchEvent(new Event("change", { bubbles: true }));
      return { texto: option.textContent.trim() };
    })()`);
    if (chosen.error) {
      return { ok: false, error: `No hay esa opción en «${found.nombre}». Opciones: ${chosen.error}` };
    }
    const screen = await this.view("escribir");
    return { ...screen, elegido: { id: found.id, nombre: found.nombre, opcion: chosen.texto } };
  }

  async cmdTecla([name]) {
    const keys = {
      Enter: { key: "Enter", code: "Enter", keyCode: 13, text: "\r" },
      Tab: { key: "Tab", code: "Tab", keyCode: 9 },
      Escape: { key: "Escape", code: "Escape", keyCode: 27 },
      Backspace: { key: "Backspace", code: "Backspace", keyCode: 8 },
      ArrowDown: { key: "ArrowDown", code: "ArrowDown", keyCode: 40 },
      ArrowUp: { key: "ArrowUp", code: "ArrowUp", keyCode: 38 },
    };
    const spec = keys[name];
    if (!spec) {
      throw new Error(`Tecla desconocida «${name}». Usa: ${Object.keys(keys).join(", ")}`);
    }
    const base = { key: spec.key, code: spec.code, windowsVirtualKeyCode: spec.keyCode, nativeVirtualKeyCode: spec.keyCode };
    await this.cdp.send("Input.dispatchKeyEvent", { type: "rawKeyDown", ...base });
    if (spec.text) {
      await this.cdp.send("Input.dispatchKeyEvent", { type: "char", text: spec.text, ...base });
    }
    await this.cdp.send("Input.dispatchKeyEvent", { type: "keyUp", ...base });
    return this.view("tecla");
  }

  async cmdDesplazar([where]) {
    const viewport = VIEWPORT.height;
    const amount = { abajo: Math.round(viewport * 0.8), arriba: -Math.round(viewport * 0.8) }[where];
    const pixels = amount !== undefined ? amount : Number(where);
    if (!Number.isFinite(pixels)) {
      throw new Error("Uso: desplazar <persona> arriba|abajo|<píxeles>");
    }
    await this.cdp.send("Input.synthesizeScrollGesture", {
      x: VIEWPORT.width / 2, y: viewport * 0.6, yDistance: -pixels, speed: 1800, gestureSourceType: "touch",
    });
    await sleep(300);
    return this.view("desplazar");
  }

  async cmdAtras() {
    await this.evaluate("history.back()");
    await sleep(300);
    return this.view("atras");
  }

  async cmdSubirFoto([id, file]) {
    if (!id || !file || !fs.existsSync(file)) {
      throw new Error("Uso: subir-foto <persona> <id> <archivo existente>");
    }
    const target = await this.cdp.send("Runtime.evaluate", {
      expression: `(() => {
        const el = (window.__simTargets || {})[${JSON.stringify(id)}];
        if (!el) { return null; }
        if (el.tagName === "INPUT" && el.type === "file") { return el; }
        // The page can hold several composers (the group page keeps a hidden one): take the input beside this button first.
        const beside = el.parentElement && el.parentElement.querySelector("input[type=file]");
        const visible = [...document.querySelectorAll("input[type=file]")].find((i) => i.parentElement.offsetParent !== null);
        return el.control || el.querySelector("input[type=file]") || beside || visible || document.querySelector("input[type=file]");
      })()`,
    });
    if (!target.result.objectId) {
      return { ok: false, error: `No encuentro un campo de archivo para «${id}»: pide ver y usa el id de un «archivo».` };
    }
    await this.cdp.send("DOM.setFileInputFiles", { files: [path.resolve(file)], objectId: target.result.objectId });
    const screen = await this.view("subir-foto");
    return { ...screen, subido: path.basename(file) };
  }

  /** `rafaga <persona> <ms> <n> [texto|id]`: touches the target (if given), then takes n screenshots ms apart WITHOUT waiting for the
   *  page to be idle (the other commands wait, so a dance or a scene would already be over): the frames of an animation. */
  async cmdRafaga([ms, count, ...query]) {
    await this.syncClock();
    const target = query.join(" ");
    if (target) {
      const found = await this.find(/^t\d+$/.test(target) ? { id: target } : { texto: target });
      if (!found.ok) {
        return found;
      }
      await this.touch(found.x, found.y);
    }
    const frames = [];
    for (let i = 0; i < Math.min(Number(count) || 4, 12); i += 1) {
      frames.push(await this.screenshot("rafaga"));
      await sleep(Math.min(Number(ms) || 500, 5000));
    }
    return { ok: true, frames };
  }

  async cmdEsperar([ms]) {
    await sleep(Math.min(Number(ms) || 1000, 30000));
    return this.view("esperar");
  }

  cmdConsola() {
    const items = this.findings.splice(0);
    return { ok: true, cantidad: items.length, hallazgos: items };
  }

  async cmdCerrar() {
    try {
      await this.cdp.send("Browser.close");
    } catch (error) {
      this.chrome.kill("SIGKILL");
    }
    setTimeout(() => process.exit(0), 300);
    return { ok: true, nota: `${this.persona}: cerrado` };
  }
}

async function daemon(run, persona) {
  const phone = new Phone(run, persona);
  await phone.start();
  let queue = Promise.resolve();
  const server = http.createServer((request, response) => {
    let body = "";
    request.on("data", (chunk) => {
      body += chunk;
    });
    request.on("end", () => {
      queue = queue.then(() => handle(phone, JSON.parse(body))).then((result) => {
        response.end(JSON.stringify(result, null, 1));
      });
    });
  });
  server.listen(0, "127.0.0.1", () => {
    fs.writeFileSync(path.join(phone.dir, "daemon.json"), JSON.stringify({ pid: process.pid, port: server.address().port, gancho: true }));
  });
}

const COMMANDS = {
  abrir: "cmdAbrir", ver: "cmdVer", tocar: "cmdTocar", escribir: "cmdEscribir", tecla: "cmdTecla", desplazar: "cmdDesplazar",
  atras: "cmdAtras", "subir-foto": "cmdSubirFoto", esperar: "cmdEsperar", rafaga: "cmdRafaga", consola: "cmdConsola",
  portapapeles: "cmdPortapapeles", pegar: "cmdPegar", dialogo: "cmdDialogo", cerrar: "cmdCerrar",
};

async function handle(phone, request) {
  const method = COMMANDS[request.command];
  if (!method) {
    return { ok: false, error: `Comando desconocido «${request.command}».\n${HELP}` };
  }
  const guard = new Promise((resolve) => {
    const error = `Tiempo agotado (${COMMAND_TIMEOUT_MS / 1000} s) en «${request.command}».`;
    setTimeout(() => resolve({ ok: false, error }), COMMAND_TIMEOUT_MS);
  });
  phone.dialogs = [];
  let result;
  try {
    result = await Promise.race([phone[method](request.args), guard]);
  } catch (error) {
    result = { ok: false, error: String(error.message || error) };
  }
  if (phone.dialogs.length && result && typeof result === "object") {
    result.dialogos = phone.dialogs.splice(0);
  }
  return result;
}

async function main() {
  const [first, ...rest] = process.argv.slice(2);
  if (first === "_daemon") {
    await daemon(rest[0], rest[1]);
    return;
  }
  try {
    const result = await client([first, ...rest]);
    console.log(JSON.stringify(result, null, 1));
    process.exit(result.ok === false ? 1 : 0);
  } catch (error) {
    console.log(JSON.stringify({ ok: false, error: String(error.message || error) }));
    process.exit(1);
  }
}

main();
