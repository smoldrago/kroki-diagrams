#!/usr/bin/env node
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [url, stepsJson] = process.argv.slice(2);
if (!url || url === "--help" || !stepsJson) {
  console.log(`usage: browser.mjs URL STEPS_JSON

Open URL in headless Chromium, run the steps through the DevTools protocol and print one JSON array with
the result of every "eval" step. Used by e2e.py to drive the generated pages like a user.

steps: {"eval": "js expression"} | {"click": [x, y]} | {"clickOn": "css selector"} | {"drag": [x1, y1, x2, y2]}
       | {"wheel": [x, y, deltaY]} | {"key": "Escape"} | {"type": "text"} | {"size": [width, height]}
       | {"navigate": "js expression that opens another page"}
The run fails after 60 seconds.
environment: CHROME_BIN (default: chromium)`);
  process.exit(url === "--help" ? 0 : 1);
}

const profile = mkdtempSync(join(tmpdir(), "kd-browser-"));
const flags = ["--headless", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=0", `--user-data-dir=${profile}`];
const chrome = spawn(process.env.CHROME_BIN || "chromium", [...flags, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const TIMEOUT = 60000;
const pending = new Map();
let socket;
let sequence = 0;

function send(method, params = {}, sessionId = undefined) {
  const id = ++sequence;
  socket.send(JSON.stringify({ id, method, params, sessionId }));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

function connect(endpoint) {
  socket = new WebSocket(endpoint);
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    const waiter = pending.get(message.id);
    if (waiter) {
      pending.delete(message.id);
      (message.error ? waiter.reject : waiter.resolve)(message.error ? new Error(message.error.message) : message.result);
    }
  });
  return new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve);
    socket.addEventListener("error", () => reject(new Error("cannot connect to Chromium")));
  });
}

function mouse(page, type, [x, y], extra = {}) {
  return send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1, ...extra }, page);
}

const actions = {
  async eval(page, expression) {
    const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, page);
    if (exceptionDetails) {
      throw new Error(`eval failed: ${expression}: ${exceptionDetails.exception?.description || exceptionDetails.text}`);
    }
    return result.value;
  },
  async click(page, point) {
    await mouse(page, "mousePressed", point);
    await mouse(page, "mouseReleased", point);
  },
  async clickOn(page, selector) {
    const center = `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      element.scrollIntoView({ block: "center" });
      const box = element.getBoundingClientRect();
      return [box.x + box.width / 2, box.y + box.height / 2];
    })()`;
    await actions.click(page, await actions.eval(page, center));
  },
  async drag(page, [x1, y1, x2, y2]) {
    await mouse(page, "mousePressed", [x1, y1]);
    await mouse(page, "mouseMoved", [(x1 + x2) / 2, (y1 + y2) / 2], { buttons: 1 });
    await mouse(page, "mouseMoved", [x2, y2], { buttons: 1 });
    await mouse(page, "mouseReleased", [x2, y2]);
  },
  wheel: (page, [x, y, deltaY]) => mouse(page, "mouseWheel", [x, y], { deltaX: 0, deltaY, button: "none" }),
  async key(page, key) {
    const text = key.length === 1 ? key : undefined;
    await send("Input.dispatchKeyEvent", { type: "keyDown", key, text }, page);
    await send("Input.dispatchKeyEvent", { type: "keyUp", key }, page);
  },
  type: (page, text) => send("Input.insertText", { text }, page),
  async navigate(page, expression) {
    const before = await actions.eval(page, "location.href");
    await actions.eval(page, `setTimeout(() => { ${expression}; })`);
    const arrived = `location.href !== ${JSON.stringify(before)} && document.readyState === "complete"`;
    while (!await actions.eval(page, arrived).catch(() => false)) {
      await new Promise((done) => setTimeout(done, 50));
    }
  },
  size: (page, [width, height]) =>
    send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false }, page),
};

async function run(endpoint) {
  await connect(endpoint);
  await send("Browser.grantPermissions", { permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"] });
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId: page } = await send("Target.attachToTarget", { targetId, flatten: true });
  await send("Runtime.enable", {}, page);
  await send("Page.enable", {}, page);
  await actions.size(page, [1280, 800]);
  await send("Page.navigate", { url }, page);
  await actions.eval(page, "new Promise((done) => document.readyState === 'complete' ? done() : addEventListener('load', done))");
  const results = [];
  for (const step of JSON.parse(stepsJson)) {
    const [name, argument] = Object.entries(step)[0];
    const value = await actions[name](page, argument);
    if (name === "eval") {
      results.push(value ?? null);
    }
  }
  return results;
}

let finished = false;

function finish(code, output) {
  if (finished) {
    return;
  }
  finished = true;
  console[code ? "error" : "log"](output);
  const exit = () => {
    try {
      rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    } catch {
      process.exitCode = code;
    }
    process.exit(code);
  };
  if (!chrome.pid || chrome.exitCode !== null) {
    exit();
    return;
  }
  chrome.on("exit", exit);
  setTimeout(() => chrome.kill("SIGKILL"), 5000);
  if (socket?.readyState === WebSocket.OPEN) {
    send("Browser.close").catch(() => chrome.kill());
  } else {
    chrome.kill();
  }
}

let log = "";
chrome.stderr.on("data", (chunk) => {
  const before = log;
  log += chunk;
  const found = log.match(/DevTools listening on (ws:\S+)/);
  if (found && !/DevTools listening on ws:\S+/.test(before)) {
    run(found[1]).then((results) => finish(0, JSON.stringify(results)), (error) => finish(1, String(error)));
  }
});
chrome.on("error", (error) => finish(1, `cannot start Chromium: ${error.message}`));
chrome.on("exit", () => finish(1, "Chromium exited before the steps were done"));
setTimeout(() => finish(1, `timed out after ${TIMEOUT / 1000} s`), TIMEOUT);
