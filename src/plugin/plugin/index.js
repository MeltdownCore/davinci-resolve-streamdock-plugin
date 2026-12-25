'use strict';

/*
 * DaVinci Resolve Shortcuts - Stream Controller / Stream Dock plugin backend.
 *
 * Runs on the Node.js 20 runtime built into Stream Controller. It uses only
 * Node's standard library, so there is nothing to bundle or install.
 */

const net = require('net');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { spawn, execFile } = require('child_process');

const PLUGIN_ROOT = path.resolve(__dirname, '..');
const LOG_DIR = path.join(__dirname, 'log');
const LOG_FILE = path.join(LOG_DIR, 'plugin.log');
const IS_MAC = process.platform === 'darwin';
const IS_WIN = process.platform === 'win32';
const PS_SCRIPT = path.join(__dirname, 'keybridge.ps1');

function ensureLogDir() {
  try { fs.mkdirSync(LOG_DIR, { recursive: true }); } catch (_) { /* ignore */ }
}
function log(...args) {
  const line = `[${new Date().toISOString()}] ${args.map((a) => (a instanceof Error ? a.stack || a.message : typeof a === 'string' ? a : JSON.stringify(a))).join(' ')}`;
  try { ensureLogDir(); fs.appendFileSync(LOG_FILE, line + '\n', 'utf8'); } catch (_) { /* ignore */ }
  try { console.error(line); } catch (_) { /* ignore */ }
}

process.on('uncaughtException', (err) => log('Uncaught exception:', err));
process.on('unhandledRejection', (err) => log('Unhandled rejection:', err));

// ---------------------------------------------------------------------------
// Argument handling
// ---------------------------------------------------------------------------
function argValue(flag) {
  const idx = process.argv.indexOf(flag);
  if (idx >= 0 && idx + 1 < process.argv.length) return process.argv[idx + 1];
  const pref = flag + '=';
  const found = process.argv.find((a) => a.startsWith(pref));
  return found ? found.slice(pref.length) : undefined;
}

const PORT = Number(argValue('-port'));
const PLUGIN_UUID = argValue('-pluginUUID') || '';
const REGISTER_EVENT = argValue('-registerEvent') || 'registerPlugin';
let launchInfo = {};
try { launchInfo = JSON.parse(argValue('-info') || '{}'); } catch (_) { launchInfo = {}; }

let catalog = { actions: {}, customUuid: '' };
try {
  catalog = JSON.parse(fs.readFileSync(path.join(PLUGIN_ROOT, 'catalog.json'), 'utf8'));
} catch (err) {
  log('Could not read catalog.json:', err.message);
}

// ---------------------------------------------------------------------------
// Small dependency-free WebSocket client (RFC 6455, text frames + ping/pong)
// ---------------------------------------------------------------------------
class WSClient {
  constructor(port, host, handlers) {
    this.port = port;
    this.host = host;
    this.handlers = handlers || {};
    this.socket = null;
    this.buffer = Buffer.alloc(0);
    this.handshakeDone = false;
    this.headerBuffer = Buffer.alloc(0);
    this.fragments = [];
    this.fragmentOpcode = 0;
    this.closed = false;
  }

  connect() {
    const key = crypto.randomBytes(16).toString('base64');
    this.socket = net.createConnection({ port: this.port, host: this.host });
    this.socket.setNoDelay(true);
    this.socket.on('connect', () => {
      const req =
        `GET / HTTP/1.1\r\n` +
        `Host: ${this.host}:${this.port}\r\n` +
        `Upgrade: websocket\r\n` +
        `Connection: Upgrade\r\n` +
        `Sec-WebSocket-Key: ${key}\r\n` +
        `Sec-WebSocket-Version: 13\r\n\r\n`;
      this.socket.write(req);
    });
    this.socket.on('data', (chunk) => this._onData(chunk));
    this.socket.on('error', (err) => {
      if (this.errorNotified) return;
      this.errorNotified = true;
      if (this.handlers.onError) this.handlers.onError(err);
      this.close();
    });
    this.socket.on('close', () => {
      this.close();
    });
  }

  _onData(chunk) {
    if (!this.handshakeDone) {
      this.headerBuffer = Buffer.concat([this.headerBuffer, chunk]);
      const end = this.headerBuffer.indexOf('\r\n\r\n');
      if (end < 0) {
        if (this.headerBuffer.length > 65536) this._fail(new Error('WebSocket handshake too large'));
        return;
      }
      const header = this.headerBuffer.subarray(0, end).toString('latin1');
      const rest = this.headerBuffer.subarray(end + 4);
      this.headerBuffer = Buffer.alloc(0);
      const statusLine = header.split('\r\n')[0] || '';
      if (!/^HTTP\/1\.1 101\b/.test(statusLine)) {
        this._fail(new Error('WebSocket upgrade rejected: ' + statusLine));
        return;
      }
      this.handshakeDone = true;
      if (this.handlers.onOpen) this.handlers.onOpen();
      if (rest.length) this._onFrames(rest);
      return;
    }
    this._onFrames(chunk);
  }

  _onFrames(chunk) {
    this.buffer = this.buffer.length ? Buffer.concat([this.buffer, chunk]) : chunk;
    while (true) {
      const buf = this.buffer;
      if (buf.length < 2) return;
      const b0 = buf[0];
      const b1 = buf[1];
      const fin = (b0 & 0x80) !== 0;
      const opcode = b0 & 0x0f;
      const masked = (b1 & 0x80) !== 0;
      let len = b1 & 0x7f;
      let offset = 2;
      if (len === 126) {
        if (buf.length < 4) return;
        len = buf.readUInt16BE(2);
        offset = 4;
      } else if (len === 127) {
        if (buf.length < 10) return;
        const high = buf.readUInt32BE(2);
        const low = buf.readUInt32BE(6);
        if (high !== 0) { this._fail(new Error('WebSocket frame too large')); return; }
        len = low;
        offset = 10;
      }
      let mask = null;
      if (masked) {
        if (buf.length < offset + 4) return;
        mask = buf.subarray(offset, offset + 4);
        offset += 4;
      }
      if (len > 16 * 1024 * 1024) { this._fail(new Error('WebSocket frame too large')); return; }
      if (buf.length < offset + len) return;
      const payload = Buffer.from(buf.subarray(offset, offset + len));
      if (mask) for (let i = 0; i < payload.length; i++) payload[i] ^= mask[i & 3];
      this.buffer = buf.subarray(offset + len);
      this._handleFrame(fin, opcode, payload);
    }
  }

  _handleFrame(fin, opcode, payload) {
    if (opcode === 0x8) { // close
      try { this._sendFrame(Buffer.alloc(0), 0x8); } catch (_) { /* ignore */ }
      this.close();
      return;
    }
    if (opcode === 0x9) { // ping
      try { this._sendFrame(payload, 0xA); } catch (_) { /* ignore */ }
      return;
    }
    if (opcode === 0xA) return; // pong
    if (opcode === 0x1 || opcode === 0x2) {
      this.fragmentOpcode = opcode;
      this.fragments = [];
      if (fin) {
        this._deliver(this.fragmentOpcode, payload);
      } else {
        this.fragments.push(payload);
      }
      return;
    }
    if (opcode === 0x0) {
      if (!this.fragmentOpcode) return;
      this.fragments.push(payload);
      if (fin) {
        const full = Buffer.concat(this.fragments);
        const op = this.fragmentOpcode;
        this.fragments = [];
        this.fragmentOpcode = 0;
        this._deliver(op, full);
      }
    }
  }

  _deliver(opcode, payload) {
    if (opcode !== 0x1) return;
    if (this.handlers.onMessage) this.handlers.onMessage(payload.toString('utf8'));
  }

  _fail(err) {
    if (!this.errorNotified) {
      this.errorNotified = true;
      if (this.handlers.onError) this.handlers.onError(err);
    }
    this.close();
  }

  _sendFrame(payload, opcode) {
    if (!this.socket || this.socket.destroyed) throw new Error('WebSocket is closed');
    const data = Buffer.isBuffer(payload) ? payload : Buffer.from(String(payload), 'utf8');
    const len = data.length;
    let header;
    if (len < 126) {
      header = Buffer.alloc(2);
      header[1] = 0x80 | len;
    } else if (len <= 0xffff) {
      header = Buffer.alloc(4);
      header[1] = 0x80 | 126;
      header.writeUInt16BE(len, 2);
    } else {
      header = Buffer.alloc(10);
      header[1] = 0x80 | 127;
      header.writeUInt32BE(0, 2);
      header.writeUInt32BE(len, 6);
    }
    header[0] = 0x80 | (opcode & 0x0f);
    const mask = crypto.randomBytes(4);
    const masked = Buffer.allocUnsafe(len);
    for (let i = 0; i < len; i++) masked[i] = data[i] ^ mask[i & 3];
    this.socket.write(Buffer.concat([header, mask, masked]));
  }

  send(text) {
    this._sendFrame(Buffer.from(String(text), 'utf8'), 0x1);
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    if (this.socket) {
      try { this.socket.end(); } catch (_) { /* ignore */ }
      try { this.socket.destroy(); } catch (_) { /* ignore */ }
    }
    if (this.handlers.onClose) this.handlers.onClose();
  }
}

// ---------------------------------------------------------------------------
// Key tokens
// ---------------------------------------------------------------------------
const MODIFIERS = new Set(['Ctrl', 'Alt', 'Shift', 'Win', 'Cmd', 'Option', 'MacCtrl']);
const ALLOWED_KEYS = new Set([
  ...MODIFIERS,
  ...'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
  ...'0123456789',
  ...Array.from({ length: 24 }, (_, i) => `F${i + 1}`),
  ',', '.', '/', '\\', ';', "'", '[', ']', '-', '=', '`',
  'Space', 'Enter', 'Tab', 'Backspace', 'Delete', 'FwdDelete', 'Insert', 'Home', 'End',
  'PageUp', 'PageDown', 'Up', 'Down', 'Left', 'Right', 'Esc',
  'Numpad0', 'Numpad1', 'Numpad2', 'Numpad3', 'Numpad4', 'Numpad5', 'Numpad6', 'Numpad7', 'Numpad8', 'Numpad9',
  'NumpadMultiply', 'NumpadAdd', 'NumpadSubtract', 'NumpadDecimal', 'NumpadDivide', 'NumpadEnter',
]);

const CAP_LABELS = {
  Backspace: 'Bksp', Delete: 'Del', FwdDelete: 'Fwd Del', PageUp: 'PgUp', PageDown: 'PgDn',
  NumpadMultiply: 'Num *', NumpadAdd: 'Num +', NumpadSubtract: 'Num -', NumpadDecimal: 'Num .',
  NumpadDivide: 'Num /', NumpadEnter: 'Num Enter', Left: '\u2190', Right: '\u2192',
  Up: '\u2191', Down: '\u2193', Esc: 'Esc', Enter: 'Enter', Space: 'Space', Tab: 'Tab', Win: 'Win',
};
for (let i = 0; i < 10; i++) CAP_LABELS[`Numpad${i}`] = `Num ${i}`;

function capLabel(token) { return CAP_LABELS[token] || token; }

function cleanTokens(input) {
  if (!Array.isArray(input)) return null;
  if (input.length < 1 || input.length > 4) return null;
  const out = [];
  const seen = new Set();
  for (const raw of input) {
    const token = String(raw);
    if (!ALLOWED_KEYS.has(token)) return null;
    if (seen.has(token)) continue;
    seen.add(token);
    out.push(token);
  }
  if (out.length < 1 || out.length > 4) return null;
  if (out.filter((t) => !MODIFIERS.has(t)).length !== 1) return null;
  return out;
}

function dedupeTokens(tokens) {
  const out = [];
  for (const token of tokens) if (!out.includes(token)) out.push(token);
  return out;
}

// Custom keys recorded on macOS can contain Cmd/Option/Control tokens. Map them
// to their Windows equals if the same Stream Controller profile is used on Windows.
function toWindowsTokens(tokens) {
  const map = { Cmd: 'Ctrl', Option: 'Alt', MacCtrl: 'Ctrl' };
  return dedupeTokens(tokens.map((t) => map[t] || t));
}

function toMacTokens(tokens) {
  const map = { Ctrl: 'Cmd', Alt: 'Option', Win: 'Cmd', Backspace: 'Delete', Delete: 'FwdDelete' };
  return dedupeTokens(tokens.map((t) => map[t] || t));
}

function cleanLabel(input) {
  const text = String(input == null ? '' : input).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim();
  return (text || 'Custom').slice(0, 22);
}

// ---------------------------------------------------------------------------
// Windows key bridge (one persistent PowerShell process)
// ---------------------------------------------------------------------------
class WindowsBridge {
  constructor(scriptPath) {
    this.scriptPath = scriptPath;
    this.proc = null;
    this.buffer = '';
    this.nextId = 1;
    this.pending = new Map();
    this.lastStderr = '';
  }

  _spawn() {
    const args = ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', this.scriptPath];
    let proc;
    try {
      proc = spawn('powershell.exe', args, { windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
    } catch (err) {
      this._failAll('Could not start the Windows key bridge: ' + err.message);
      return;
    }
    this.proc = proc;
    this.buffer = '';
    this.lastStderr = '';
    if (proc.stdout) {
      proc.stdout.setEncoding('utf8');
      proc.stdout.on('data', (chunk) => this._onData(chunk));
    }
    if (proc.stderr) {
      proc.stderr.setEncoding('utf8');
      proc.stderr.on('data', (chunk) => {
        this.lastStderr = String(chunk).trim().slice(-600);
        log('PowerShell:', this.lastStderr);
      });
    }
    if (proc.stdin) {
      proc.stdin.on('error', (err) => log('PowerShell stdin error:', err.message));
    }
    proc.on('error', (err) => {
      log('PowerShell failed:', err.message);
      if (this.proc === proc) this.proc = null;
      this._failAll('The Windows key bridge could not start: ' + err.message);
    });
    proc.on('exit', (code, signal) => {
      log(`PowerShell key bridge exited (code=${code}, signal=${signal})`);
      if (this.proc === proc) this.proc = null;
      this._failAll(this.lastStderr ? `The Windows key bridge stopped: ${this.lastStderr.split(/\r?\n/)[0]}` : 'The Windows key bridge stopped unexpectedly.');
    });
  }

  _onData(chunk) {
    this.buffer += chunk;
    let idx;
    while ((idx = this.buffer.indexOf('\n')) >= 0) {
      const line = this.buffer.slice(0, idx).replace(/\r$/, '').trim();
      this.buffer = this.buffer.slice(idx + 1);
      if (!line) continue;
      let msg;
      try { msg = JSON.parse(line); } catch (_) { log('Key bridge output:', line.slice(0, 300)); continue; }
      const pending = this.pending.get(msg.id);
      if (!pending) continue;
      this.pending.delete(msg.id);
      clearTimeout(pending.timer);
      if (msg.ok) pending.resolve();
      else pending.reject(new Error(msg.error || 'The shortcut could not be sent.'));
    }
  }

  _failAll(message) {
    for (const pending of this.pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(new Error(message));
    }
    this.pending.clear();
  }

  press(tokens, focus) {
    return new Promise((resolve, reject) => {
      if (!this.proc) this._spawn();
      const proc = this.proc;
      if (!proc || !proc.stdin || !proc.stdin.writable) {
        reject(new Error(this.lastStderr || 'The Windows key bridge is not available.'));
        return;
      }
      const id = this.nextId++;
      const timer = setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error('The Windows key bridge did not answer in time.'));
        }
      }, 10000);
      this.pending.set(id, { resolve, reject, timer });
      try {
        proc.stdin.write(JSON.stringify({ id, keys: tokens, focus: !!focus }) + '\n');
      } catch (err) {
        clearTimeout(timer);
        this.pending.delete(id);
        reject(err);
      }
    });
  }

  warmUp() {
    if (!this.proc) this._spawn();
  }

  dispose() {
    const proc = this.proc;
    this.proc = null;
    this._failAll('The plugin is closing.');
    if (proc) {
      try { proc.stdin.end(); } catch (_) { /* ignore */ }
      try { proc.kill(); } catch (_) { /* ignore */ }
    }
  }
}

// ---------------------------------------------------------------------------
// macOS key sender (osascript + System Events)
// ---------------------------------------------------------------------------
const MAC_KEY_CODES = {
  A: 0, S: 1, D: 2, F: 3, H: 4, G: 5, Z: 6, X: 7, C: 8, V: 9, B: 11, Q: 12, W: 13, E: 14, R: 15, Y: 16, T: 17,
  1: 18, 2: 19, 3: 20, 4: 21, 6: 22, 5: 23, '=': 24, 9: 25, 7: 26, '-': 27, 8: 28, 0: 29,
  ']': 30, O: 31, U: 32, '[': 33, I: 34, P: 35, Enter: 36, L: 37, J: 38, "'": 39, K: 40, ';': 41, '\\': 42,
  ',': 43, '/': 44, N: 45, M: 46, '.': 47, Tab: 48, Space: 49, '`': 50, Backspace: 51, Delete: 51, Esc: 53,
  F1: 122, F2: 120, F3: 99, F4: 118, F5: 96, F6: 97, F7: 98, F8: 100, F9: 101, F10: 109, F11: 103, F12: 111,
  F13: 105, F14: 107, F15: 113, F16: 106, F17: 64, F18: 79, F19: 80, F20: 90,
  FwdDelete: 117, Home: 115, End: 119, PageUp: 116, PageDown: 121, Left: 123, Right: 124, Down: 125, Up: 126,
  Numpad0: 82, Numpad1: 83, Numpad2: 84, Numpad3: 85, Numpad4: 86, Numpad5: 87, Numpad6: 88, Numpad7: 89,
  Numpad8: 91, Numpad9: 92, NumpadMultiply: 67, NumpadAdd: 69, NumpadSubtract: 78, NumpadDecimal: 65,
  NumpadDivide: 75, NumpadEnter: 76, Insert: 114,
};
const MAC_MODIFIERS = {
  Cmd: 'command down', Ctrl: 'control down', Option: 'option down', Alt: 'option down',
  Shift: 'shift down', Win: 'command down', MacCtrl: 'control down',
};

function pressMac(tokens, focus) {
  return new Promise((resolve, reject) => {
    const mods = [];
    const codes = [];
    for (const token of tokens) {
      if (MAC_MODIFIERS[token]) {
        if (!mods.includes(MAC_MODIFIERS[token])) mods.push(MAC_MODIFIERS[token]);
      } else if (Object.prototype.hasOwnProperty.call(MAC_KEY_CODES, token)) {
        codes.push(MAC_KEY_CODES[token]);
      } else {
        reject(new Error(`Unsupported macOS key: ${token}`));
        return;
      }
    }
    if (!codes.length) { reject(new Error('The shortcut has no main key.')); return; }
    const lines = [];
    if (focus) {
      lines.push('if application "DaVinci Resolve" is running then');
      lines.push('  tell application "DaVinci Resolve" to activate');
      lines.push('else');
      lines.push('  error "DaVinci Resolve is not running."');
      lines.push('end if');
      lines.push('delay 0.12');
    }
    for (const code of codes) {
      lines.push(`tell application "System Events" to key code ${code}${mods.length ? ` using {${mods.join(', ')}}` : ''}`);
    }
    const args = [];
    for (const line of lines) args.push('-e', line);
    execFile('osascript', args, { timeout: 8000 }, (err, _stdout, stderr) => {
      if (!err) { resolve(); return; }
      let msg = String(stderr || err.message || '').trim();
      if (/assistive|accessibility|not allowed|1743|1002/i.test(msg)) {
        msg = 'macOS blocked key sending. Allow Stream Controller in System Settings > Privacy & Security > Accessibility.';
      } else if (/not running/i.test(msg)) {
        msg = 'DaVinci Resolve is not running.';
      } else if (err.killed) {
        msg = 'The key send timed out.';
      }
      reject(new Error(msg || 'The shortcut could not be sent.'));
    });
  });
}

// ---------------------------------------------------------------------------
// Custom key face (SVG Tiny 1.2 friendly)
// ---------------------------------------------------------------------------
function xmlEscape(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[ch]));
}

function wrapLabel(text, size, maxW = 126) {
  const words = String(text).split(/\s+/).filter(Boolean);
  const width = (value) => estimateTextWidth(value, size);
  const lines = [];
  let cur = '';
  for (const word of words) {
    const trial = cur ? `${cur} ${word}` : word;
    if (width(trial) <= maxW || !cur) cur = trial;
    else { lines.push(cur); cur = word; }
  }
  if (cur) lines.push(cur);
  // Avoid a lonely short word on the second line (for example "Lock Audio" / "1").
  if (lines.length === 2 && words.length > 1) {
    let best = lines;
    let bestW = Math.max(width(lines[0]), width(lines[1]));
    for (let cut = 1; cut < words.length; cut++) {
      const a = words.slice(0, cut).join(' ');
      const b = words.slice(cut).join(' ');
      if (width(a) <= maxW && width(b) <= maxW && Math.max(width(a), width(b)) < bestW - 0.01) {
        best = [a, b];
        bestW = Math.max(width(a), width(b));
      }
    }
    return best;
  }
  return lines;
}

function estimateTextWidth(text, size) {
  let units = 0;
  for (const ch of String(text)) {
    if ('ilI.,:;!|\'`'.includes(ch)) units += 0.32;
    else if ('mwMW@'.includes(ch)) units += 0.86;
    else if (ch === ' ') units += 0.3;
    else if (ch >= 'A' && ch <= 'Z') units += 0.68;
    else units += 0.57;
  }
  return units * size + 1.5;
}

function customKeySvg(settings, width, height) {
  const W = width > 0 ? width : 144;
  const H = height > 0 ? height : 144;
  const X = (v) => +(v * W / 144).toFixed(2);
  const Y = (v) => +(v * H / 144).toFixed(2);
  const U = (v) => +(v * Math.min(W / 144, H / 144)).toFixed(2);
  // Rose theme that matches the generated custom-shortcut tile.
  const accent = 'rgb(230,112,142)';
  const accentBright = 'rgb(244,191,204)';
  const darkText = 'rgb(9,14,23)';
  const lightCap = 'rgb(239,237,245)';
  const parts = [];
  parts.push(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`);
  parts.push(`<rect x="0" y="0" width="${W}" height="${H}" fill="rgb(25,19,33)"/>`);

  // Soft top-right rose glow, built from solid rings for SVG Tiny 1.2.
  parts.push(`<circle cx="${X(124)}" cy="${Y(16)}" r="${U(80)}" fill="rgb(49,33,49)"/>`);
  parts.push(`<circle cx="${X(124)}" cy="${Y(16)}" r="${U(57)}" fill="rgb(66,41,58)"/>`);
  parts.push(`<circle cx="${X(124)}" cy="${Y(16)}" r="${U(35)}" fill="rgb(88,50,69)"/>`);

  // Dot pattern with a few cool violet dots for contrast.
  for (let gy = 0; gy < 9; gy++) {
    for (let gx = 0; gx < 9; gx++) {
      const dx = 8 + gx * 15 + (gy % 2 ? 4.5 : 0);
      const dy = 7 + gy * 15;
      if (dx > 140) continue;
      const t = (gx * 5 + gy * 7) % 5;
      const dr = t === 0 ? 2.0 : t === 1 ? 1.3 : 1.7;
      const fill = (gx + gy) % 3 === 0 ? 'rgb(49,40,73)' : (t === 0 ? 'rgb(86,48,65)' : 'rgb(58,36,53)');
      parts.push(`<circle cx="${X(dx)}" cy="${Y(dy)}" r="${U(dr)}" fill="${fill}"/>`);
    }
  }

  // Large faint record watermark.
  parts.push(`<g transform="rotate(-7 ${X(100)} ${Y(68)})">`);
  parts.push(`<circle cx="${X(100)}" cy="${Y(68)}" r="${U(25.5)}" fill="none" stroke="rgb(84,50,67)" stroke-width="${U(7.2)}"/>`);
  parts.push(`<circle cx="${X(100)}" cy="${Y(68)}" r="${U(13.4)}" fill="rgb(84,50,67)"/>`);
  parts.push('</g>');

  // Coloured edge highlight.
  parts.push(`<rect x="${X(1)}" y="${Y(1)}" width="${W - X(2)}" height="${H - Y(2)}" rx="${U(12)}" fill="none" stroke="rgb(97,63,82)" stroke-width="${U(1.1)}"/>`);

  // Badge.
  const badge = 'CUSTOM';
  const badgeSize = U(8.4);
  const badgeW = 23 + estimateTextWidth(badge, 8.4) + 7;
  parts.push(`<rect x="${X(9)}" y="${Y(8)}" width="${X(badgeW)}" height="${Y(17)}" rx="${U(8.5)}" fill="rgb(76,46,63)" stroke="rgb(172,89,112)" stroke-width="${U(1)}"/>`);
  parts.push(`<circle cx="${X(16.9)}" cy="${Y(16.5)}" r="${U(2.8)}" fill="rgb(234,133,159)"/>`);
  parts.push(`<text x="${X(23)}" y="${Y(19.3)}" font-family="Arial" font-size="${badgeSize}" font-weight="bold" fill="${accentBright}" text-anchor="start">${badge}</text>`);

  // Record icon chip, top right.
  parts.push(`<rect x="${X(108.5)}" y="${Y(8)}" width="${X(26)}" height="${Y(26)}" rx="${U(8.5)}" fill="rgb(49,31,43)" stroke="rgb(186,102,127)" stroke-width="${U(1.1)}"/>`);
  parts.push(`<circle cx="${X(121.5)}" cy="${Y(21)}" r="${U(5.8)}" fill="none" stroke="${accentBright}" stroke-width="${U(1.65)}"/>`);
  parts.push(`<circle cx="${X(121.5)}" cy="${Y(21)}" r="${U(3.05)}" fill="${accentBright}"/>`);

  // Label + keycaps.
  const label = cleanLabel(settings && settings.label);
  const tokens = cleanTokens(settings && settings.keys);
  let size = 21.5;
  let lines = [label];
  for (const s of [21.5, 20.5, 19.5, 18.5, 17.5, 16.5, 15.5, 14.5, 13.5, 12.5, 11.5, 10.5, 9.5]) {
    const candidate = wrapLabel(label, s, 126);
    if (candidate.length <= 3 && candidate.every((l) => estimateTextWidth(l, s) <= 127.5)) {
      size = s; lines = candidate; break;
    }
    size = s; lines = candidate;
  }
  const labelCy = tokens ? 61.5 : 58;
  const lh = size * 1.07;
  lines.slice(0, 3).forEach((line, i) => {
    const cy = labelCy + (i - (lines.length - 1) / 2) * lh;
    parts.push(`<text x="${X(72)}" y="${Y(cy + size * 0.35 + 1.15)}" font-family="Arial" font-size="${U(size)}" font-weight="bold" fill="rgb(11,8,17)" text-anchor="middle">${xmlEscape(line)}</text>`);
    parts.push(`<text x="${X(72)}" y="${Y(cy + size * 0.35)}" font-family="Arial" font-size="${U(size)}" font-weight="bold" fill="rgb(247,250,252)" text-anchor="middle">${xmlEscape(line)}</text>`);
  });

  if (!tokens) {
    parts.push(`<text x="${X(72)}" y="${Y(89)}" font-family="Arial" font-size="${U(13)}" fill="rgb(203,189,207)" text-anchor="middle">Set keys</text>`);
    parts.push(`<text x="${X(72)}" y="${Y(105)}" font-family="Arial" font-size="${U(13)}" fill="rgb(203,189,207)" text-anchor="middle">in panel</text>`);
  } else {
    const caps = tokens.map((t) => ({ text: capLabel(t), mod: MODIFIERS.has(t) }));
    const measure = (c, cf) => estimateTextWidth(c.text, cf);
    const layout = (cf, capH, pad, gap, rows) => {
      const widths = caps.map((c) => measure(c, cf) + pad * 2);
      if (rows === 1) return [{ caps, widths }];
      let best = null;
      for (let cut = 1; cut < caps.length; cut++) {
        const w1 = widths.slice(0, cut).reduce((a, b) => a + b, 0) + gap * (cut - 1);
        const w2 = widths.slice(cut).reduce((a, b) => a + b, 0) + gap * (caps.length - cut - 1);
        const score = Math.max(w1, w2);
        if (!best || score < best.score) best = { score, cut };
      }
      const cut = best.cut;
      return [
        { caps: caps.slice(0, cut), widths: widths.slice(0, cut) },
        { caps: caps.slice(cut), widths: widths.slice(cut) },
      ];
    };
    const options = [
      { cf: 13.2, capH: 24, pad: 6.5, gap: 4.5, rowGap: 5.5, rows: 1 },
      { cf: 11.8, capH: 22, pad: 5.5, gap: 4.0, rowGap: 5.0, rows: 1 },
      { cf: 11.8, capH: 20.5, pad: 5.5, gap: 4.2, rowGap: 5.0, rows: 2 },
      { cf: 10.6, capH: 19, pad: 5.0, gap: 3.8, rowGap: 4.5, rows: 2 },
    ];
    let chosen = null;
    for (const opt of options) {
      const rows = layout(opt.cf, opt.capH, opt.pad, opt.gap, opt.rows);
      const fits = rows.every((row) => row.widths.reduce((a, b) => a + b, 0) + opt.gap * (row.caps.length - 1) <= 125.5);
      if (fits) { chosen = { ...opt, rowsData: rows }; break; }
    }
    if (!chosen) {
      const opt = options[options.length - 1];
      chosen = { ...opt, rowsData: layout(opt.cf, opt.capH, opt.pad, opt.gap, opt.rows) };
    }
    const totalH = chosen.rowsData.length * chosen.capH + (chosen.rowsData.length - 1) * chosen.rowGap;
    let y = 135.5 - totalH;
    for (const row of chosen.rowsData) {
      const rowW = row.widths.reduce((a, b) => a + b, 0) + chosen.gap * (row.caps.length - 1);
      let x = 72 - rowW / 2;
      for (let i = 0; i < row.caps.length; i++) {
        const cap = row.caps[i];
        const w = row.widths[i];
        const fill = cap.mod ? accent : lightCap;
        parts.push(`<rect x="${X(x + 0.4)}" y="${Y(y + 1.4)}" width="${X(w)}" height="${Y(chosen.capH)}" rx="${U(6)}" fill="rgb(13,10,19)"/>`);
        parts.push(`<rect x="${X(x)}" y="${Y(y)}" width="${X(w)}" height="${Y(chosen.capH)}" rx="${U(6)}" fill="${fill}"/>`);
        parts.push(`<text x="${X(x + w / 2)}" y="${Y(y + chosen.capH / 2 + chosen.cf * 0.36)}" font-family="Arial" font-size="${U(chosen.cf)}" font-weight="bold" fill="${darkText}" text-anchor="middle">${xmlEscape(cap.text)}</text>`);
        x += w + chosen.gap;
      }
      y += chosen.capH + chosen.rowGap;
    }
  }
  parts.push('</svg>');
  return parts.join('');
}

function svgDataUrl(svg) {
  return 'data:image/svg+xml;charset=utf8,' + encodeURIComponent(svg);
}

// ---------------------------------------------------------------------------
// Plugin runtime
// ---------------------------------------------------------------------------
const contexts = new Map();
let ws = null;
let bridge = null;

function send(message) {
  if (!ws || ws.closed) return;
  try { ws.send(JSON.stringify(message)); } catch (err) { log('send failed:', err.message); }
}

function showOk(context) { send({ event: 'showOk', context }); }
function showAlert(context) { send({ event: 'showAlert', context }); }

function settingsFor(info) {
  const defaults = (catalog.actions[info.action] || info.action === catalog.customUuid) ? { focus: true } : {};
  if (info.action === catalog.customUuid) {
    return { focus: info.settings.focus !== false, keys: Array.isArray(info.settings.keys) ? info.settings.keys : [], label: info.settings.label || 'Custom' };
  }
  return { ...defaults, ...info.settings, focus: info.settings.focus !== false };
}

function renderCustom(context, payload) {
  const info = contexts.get(context);
  if (!info) return;
  const w = Number(payload && payload.width);
  const h = Number(payload && payload.height);
  if (Number.isFinite(w) && w > 0 && Number.isFinite(h) && h > 0) {
    info.dimensions = { width: w, height: h };
  }
  const dims = info.dimensions || { width: 144, height: 144 };
  const svg = customKeySvg(info.settings, dims.width, dims.height);
  send({ event: 'setImage', context, payload: { target: 0, image: svgDataUrl(svg) } });
}

function sendKeysFor(context) {
  const record = contexts.get(context);
  const actionUuid = record ? record.action : null;
  if (!record) {
    log('key press for unknown context', context);
    showAlert(context);
    return;
  }
  const settings = record.settings || { focus: true };
  const focus = settings.focus !== false;

  let tokens = null;
  if (record.action === catalog.customUuid) {
    const canonical = cleanTokens(settings.keys);
    if (!canonical) { showAlert(context); return; }
    tokens = IS_MAC ? toMacTokens(canonical) : toWindowsTokens(canonical);
  } else {
    const entry = catalog.actions[record.action];
    if (!entry) { log('unknown action', record.action); showAlert(context); return; }
    tokens = IS_MAC ? entry.macKeys : entry.keys;
  }
  if (!Array.isArray(tokens) || !tokens.length) { showAlert(context); return; }

  let promise;
  if (IS_WIN) {
    if (!bridge) bridge = new WindowsBridge(PS_SCRIPT);
    promise = bridge.press(tokens, focus);
  } else if (IS_MAC) {
    promise = pressMac(tokens, focus);
  } else {
    promise = Promise.reject(new Error('This plugin supports Windows and macOS only.'));
  }
  promise.then(() => {
    showOk(context);
  }).catch((err) => {
    log('Shortcut failed:', actionUuid, err.message);
    showAlert(context);
  });
}

function handleEvent(data) {
  if (!data || typeof data !== 'object') return;
  const event = data.event;
  const context = data.context;
  const payload = data.payload || {};

  if (event === 'willAppear') {
    let settings = payload.settings && typeof payload.settings === 'object' ? payload.settings : {};
    const info = { action: data.action, settings: {}, dimensions: null };
    contexts.set(context, info);
    info.settings = settingsFor({ action: data.action, settings });
    if (Number.isFinite(payload.width) && Number.isFinite(payload.height)) {
      info.dimensions = { width: payload.width, height: payload.height };
    }
    if (data.action === catalog.customUuid) renderCustom(context, payload);
    return;
  }
  if (event === 'willDisappear') {
    contexts.delete(context);
    return;
  }
  if (event === 'didReceiveSettings') {
    const record = contexts.get(context) || { action: data.action, settings: {}, dimensions: null };
    record.action = data.action || record.action;
    const incoming = payload.settings && typeof payload.settings === 'object' ? payload.settings : {};
    record.settings = settingsFor({ action: record.action, settings: incoming });
    contexts.set(context, record);
    if (record.action === catalog.customUuid) renderCustom(context, payload);
    return;
  }
  if (event === 'keyUp') {
    const record = contexts.get(context);
    if (record && Number.isFinite(payload.width) && Number.isFinite(payload.height)) {
      record.dimensions = { width: payload.width, height: payload.height };
    }
    sendKeysFor(context);
    return;
  }
  if (event === 'propertyInspectorDidAppear') {
    if (data.action === catalog.customUuid) {
      const record = contexts.get(context);
      const settings = record ? record.settings : { focus: true, keys: [], label: 'Custom' };
      send({
        event: 'sendToPropertyInspector',
        action: data.action,
        context,
        payload: { type: 'custom-state', settings },
      });
    }
    return;
  }
  if (event === 'sendToPlugin') {
    // The Property Inspector saves through setSettings directly; nothing else is needed.
    return;
  }
}

function shutdown(reason) {
  if (bridge) { bridge.dispose(); bridge = null; }
  if (ws) { ws.close(); }
  if (reason) log('Plugin stopping:', reason);
}

process.on('SIGINT', () => { shutdown('SIGINT'); process.exit(0); });
process.on('SIGTERM', () => { shutdown('SIGTERM'); process.exit(0); });
process.on('exit', () => { if (bridge) { try { bridge.dispose(); } catch (_) { /* ignore */ } } });

if (!Number.isInteger(PORT) || PORT <= 0 || PORT > 65535) {
  log('Invalid or missing -port argument:', process.argv.slice(2).join(' '));
  process.exit(1);
}

log(`Starting DaVinci Resolve Shortcuts (platform=${process.platform}, actions=${Object.keys(catalog.actions).length + 1}, info=${JSON.stringify(launchInfo.application || {})})`);

ws = new WSClient(PORT, '127.0.0.1', {
  onOpen() {
    try {
      ws.send(JSON.stringify({ uuid: PLUGIN_UUID, event: REGISTER_EVENT }));
      // Ask for global settings once, matching the official plugin handshake.
      ws.send(JSON.stringify({ event: 'getGlobalSettings', context: PLUGIN_UUID }));
      // Start the Windows key bridge now so the first key press does not wait for PowerShell.
      if (IS_WIN) {
        if (!bridge) bridge = new WindowsBridge(PS_SCRIPT);
        bridge.warmUp();
      }
    } catch (err) {
      log('Registration failed:', err.message);
    }
  },
  onMessage(text) {
    let data;
    try { data = JSON.parse(text); } catch (err) { log('Bad message from Stream Controller:', err.message); return; }
    try {
      handleEvent(data);
    } catch (err) {
      log('Event handler error:', err);
    }
  },
  onError(err) {
    log('WebSocket error:', err.message);
  },
  onClose() {
    if (bridge) { bridge.dispose(); bridge = null; }
    process.exit(0);
  },
});

ws.connect();
