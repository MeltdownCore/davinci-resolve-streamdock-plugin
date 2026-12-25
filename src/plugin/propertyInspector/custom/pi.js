/* Property Inspector for the Custom Shortcut (record keys) action. */
(function () {
  'use strict';

  const IS_MAC = /Mac|iPhone|iPad/i.test(navigator.platform || '') || /Mac OS X/i.test(navigator.userAgent || '');
  const KEY_NAMES = {
    Backspace: IS_MAC ? 'Delete' : 'Bksp', Delete: IS_MAC ? 'Fwd Del' : 'Del', Space: 'Space', Enter: 'Enter',
    Tab: 'Tab', PageUp: 'PgUp', PageDown: 'PgDn', Up: '\u2191', Down: '\u2193', Left: '\u2190', Right: '\u2192',
    Insert: 'Insert', Home: 'Home', End: 'End', NumpadMultiply: 'Num *', NumpadAdd: 'Num +',
    NumpadSubtract: 'Num -', NumpadDecimal: 'Num .', NumpadDivide: 'Num /', NumpadEnter: 'Num Enter',
  };
  for (let i = 0; i < 10; i++) KEY_NAMES['Numpad' + i] = 'Num ' + i;

  const $ = (id) => document.getElementById(id);
  const state = { focus: true, keys: [], label: 'Custom' };
  let ws = null;
  let uuid = '';
  let registerEvent = '';
  let actionInfo = null;
  let recording = false;
  let heldMods = [];
  let autoLabel = '';
  let saveTimer = null;
  let dirty = false;
  let statusTimer = null;

  function isModifierToken(token) {
    return ['Ctrl', 'Alt', 'Shift', 'Win', 'Cmd', 'Option', 'MacCtrl'].includes(token);
  }

  function displayToken(token) {
    if (IS_MAC) {
      if (token === 'Ctrl' || token === 'Cmd') return 'Cmd';
      if (token === 'Alt' || token === 'Option') return 'Option';
      if (token === 'Win') return 'Cmd';
      if (token === 'MacCtrl') return 'Control';
    } else {
      if (token === 'Cmd') return 'Win';
      if (token === 'Option') return 'Alt';
      if (token === 'MacCtrl') return 'Ctrl';
    }
    return KEY_NAMES[token] || token;
  }

  function comboText(tokens) {
    return tokens.map(displayToken).join('+');
  }

  function setStatus(text, kind) {
    const el = $('status');
    el.textContent = text || '';
    el.className = 'status' + (kind ? ' ' + kind : '');
    if (statusTimer) { clearTimeout(statusTimer); statusTimer = null; }
    if (text && kind !== 'error') {
      statusTimer = setTimeout(() => {
        if (el.textContent === text) { el.textContent = ''; el.className = 'status'; }
      }, 2800);
    }
  }

  function makeCap(label, isMod) {
    const cap = document.createElement('kbd');
    cap.textContent = label;
    if (isMod) cap.className = 'mod';
    return cap;
  }

  function renderChips(container, tokens, emptyText, addPluses) {
    container.textContent = '';
    if (!tokens.length) {
      const empty = document.createElement('span');
      empty.className = 'combo-empty';
      empty.textContent = emptyText;
      container.appendChild(empty);
      return;
    }
    tokens.forEach((token, i) => {
      if (i > 0 && addPluses) {
        const plus = document.createElement('span');
        plus.className = 'combo-plus';
        plus.textContent = '+';
        container.appendChild(plus);
      }
      container.appendChild(makeCap(displayToken(token), isModifierToken(token)));
    });
  }

  function renderCombo() {
    const box = $('comboBox');
    if (recording) return;
    box.classList.remove('recording');
    renderChips(box, state.keys, 'No keys recorded yet. Click Record shortcut and press your keys.', true);
    $('heldRow').textContent = '';
  }

  function renderHeld() {
    const row = $('heldRow');
    row.textContent = '';
    if (!heldMods.length) {
      row.textContent = 'Waiting for keys… hold modifiers, then press the main key.';
      return;
    }
    row.appendChild(document.createTextNode('Held: '));
    heldMods.forEach((token) => row.appendChild(makeCap(displayToken(token), true)));
  }

  function syncFocus() {
    $('focus').checked = state.focus !== false;
  }

  function syncLabelInput(force) {
    const input = $('labelInput');
    if (force || document.activeElement !== input) {
      if (input.value !== state.label) input.value = state.label;
    }
  }

  function applySettings(incoming) {
    const s = incoming && typeof incoming === 'object' ? incoming : {};
    state.focus = s.focus !== false;
    state.keys = Array.isArray(s.keys) ? s.keys.filter((t) => typeof t === 'string').slice(0, 5) : [];
    state.label = typeof s.label === 'string' && s.label.length ? s.label : 'Custom';
    autoLabel = state.keys.length ? comboText(state.keys).slice(0, 18) : '';
    syncFocus();
    syncLabelInput(false);
    if (!recording) renderCombo();
  }

  function saveNow() {
    if (!ws || ws.readyState !== 1) { dirty = true; return; }
    dirty = false;
    try {
      ws.send(JSON.stringify({
        event: 'setSettings',
        context: uuid,
        payload: { focus: state.focus !== false, keys: state.keys.slice(), label: state.label || 'Custom' },
      }));
    } catch (_) {
      dirty = true;
    }
  }

  function saveDebounced() {
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { saveTimer = null; saveNow(); }, 260);
  }

  // ------------------------------------------------------------------
  // Key recording
  // ------------------------------------------------------------------
  function isModifierCode(code) {
    return /^(Control|Shift|Alt|Meta|OS)(Left|Right)$/.test(code);
  }

  function modifiersFromEvent(e) {
    if (IS_MAC) {
      const mods = [];
      if (e.ctrlKey) mods.push('MacCtrl');
      if (e.altKey) mods.push('Option');
      if (e.shiftKey) mods.push('Shift');
      if (e.metaKey) mods.push('Cmd');
      return mods;
    }
    const mods = [];
    if (e.ctrlKey) mods.push('Ctrl');
    if (e.altKey) mods.push('Alt');
    if (e.shiftKey) mods.push('Shift');
    if (e.metaKey) mods.push('Win');
    return mods;
  }

  function mainTokenFromEvent(e) {
    const code = e.code || '';
    if (/^Key[A-Z]$/.test(code)) return code.slice(3);
    if (/^Digit[0-9]$/.test(code)) return code.slice(5);
    if (/^F(?:[1-9]|1[0-9]|20)$/.test(code)) return code;
    if (/^Numpad[0-9]$/.test(code)) return code;
    const map = {
      NumpadMultiply: 'NumpadMultiply', NumpadAdd: 'NumpadAdd', NumpadSubtract: 'NumpadSubtract',
      NumpadDecimal: 'NumpadDecimal', NumpadDivide: 'NumpadDivide', NumpadEnter: 'NumpadEnter',
      Comma: ',', Period: '.', Slash: '/', Backslash: '\\', Semicolon: ';', Quote: "'",
      BracketLeft: '[', BracketRight: ']', Minus: '-', Equal: '=', Backquote: '`',
      Space: 'Space', Enter: 'Enter', Tab: 'Tab', Backspace: 'Backspace', Delete: 'Delete',
      Insert: 'Insert', Home: 'Home', End: 'End', PageUp: 'PageUp', PageDown: 'PageDown',
      ArrowUp: 'Up', ArrowDown: 'Down', ArrowLeft: 'Left', ArrowRight: 'Right',
    };
    return Object.prototype.hasOwnProperty.call(map, code) ? map[code] : null;
  }

  function startRecording() {
    if (recording) { cancelRecording(); return; }
    if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; saveNow(); }
    recording = true;
    heldMods = [];
    if (document.activeElement && typeof document.activeElement.blur === 'function') document.activeElement.blur();

    const btn = $('recordBtn');
    btn.textContent = 'Press shortcut… (Esc cancels)';
    btn.classList.add('recording');
    const box = $('comboBox');
    box.classList.add('recording');
    box.textContent = '';
    const waiting = document.createElement('span');
    waiting.className = 'combo-empty';
    waiting.textContent = 'Listening for your shortcut…';
    box.appendChild(waiting);
    renderHeld();
    setStatus('');
  }

  function cancelRecording() {
    if (!recording) return;
    recording = false;
    heldMods = [];
    const btn = $('recordBtn');
    btn.textContent = 'Record shortcut';
    btn.classList.remove('recording');
    renderCombo();
    setStatus('Recording cancelled.');
  }

  function finishRecording(tokens) {
    const wasAuto = !state.label || state.label === 'Custom' || (autoLabel && state.label === autoLabel);
    recording = false;
    heldMods = [];
    state.keys = tokens.slice();
    if (wasAuto) {
      state.label = comboText(state.keys).slice(0, 18);
    }
    autoLabel = comboText(state.keys).slice(0, 18);
    const btn = $('recordBtn');
    btn.textContent = 'Record shortcut';
    btn.classList.remove('recording');
    syncLabelInput(true);
    renderCombo();
    saveNow();
    setStatus('Shortcut saved: ' + comboText(state.keys), 'ok');
  }

  function onKeyDown(e) {
    if (!recording) return;
    if (e.code === 'Escape' && !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey) {
      e.preventDefault();
      e.stopPropagation();
      cancelRecording();
      return;
    }
    e.preventDefault();
    e.stopPropagation();
    if (e.repeat) return;
    if (isModifierCode(e.code)) {
      heldMods = modifiersFromEvent(e);
      renderHeld();
      return;
    }
    const main = mainTokenFromEvent(e);
    if (!main) {
      setStatus('That key is not supported. Try a letter, number, F-key, arrow, or a common symbol key.', 'error');
      return;
    }
    const mods = modifiersFromEvent(e);
    const tokens = mods.concat(main);
    if (tokens.length > 4) {
      setStatus('Too many keys. Use up to three modifiers plus one main key.', 'error');
      return;
    }
    finishRecording(tokens);
  }

  function onKeyUp(e) {
    if (!recording) return;
    e.preventDefault();
    e.stopPropagation();
    if (isModifierCode(e.code)) {
      heldMods = modifiersFromEvent(e);
      renderHeld();
    }
  }

  // ------------------------------------------------------------------
  // UI wiring
  // ------------------------------------------------------------------
  function bindUi() {
    $('recordBtn').addEventListener('click', startRecording);
    $('clearBtn').addEventListener('click', function () {
      if (recording) cancelRecording();
      const hadAuto = !state.label || state.label === 'Custom' || (autoLabel && state.label === autoLabel);
      state.keys = [];
      autoLabel = '';
      if (hadAuto) state.label = 'Custom';
      syncLabelInput(true);
      renderCombo();
      saveNow();
      setStatus('Shortcut cleared.', 'ok');
    });
    $('labelInput').addEventListener('input', function () {
      state.label = $('labelInput').value.slice(0, 18);
      autoLabel = state.keys.length && state.label === comboText(state.keys).slice(0, 18) ? state.label : '';
      saveDebounced();
    });
    $('focus').addEventListener('change', function () {
      state.focus = $('focus').checked;
      saveNow();
      setStatus(state.focus ? 'Keys will focus Resolve first.' : 'Keys will go to the active app.', 'ok');
    });
    window.addEventListener('keydown', onKeyDown, true);
    window.addEventListener('keyup', onKeyUp, true);
  }

  function parseActionInfo(inActionInfo, inInfo) {
    let parsed = null;
    try { parsed = typeof inActionInfo === 'string' ? JSON.parse(inActionInfo) : (inActionInfo || null); } catch (_) { parsed = null; }
    if (!parsed || !parsed.action) {
      try {
        const fallback = typeof inInfo === 'string' ? JSON.parse(inInfo) : inInfo;
        if (fallback && fallback.action) parsed = fallback;
      } catch (_) { /* ignore */ }
    }
    return parsed || {};
  }

  window.connectElgatoStreamDeckSocket = function (inPort, inUUID, inRegisterEvent, inInfo, inActionInfo) {
    uuid = inUUID;
    registerEvent = inRegisterEvent;
    actionInfo = parseActionInfo(inActionInfo, inInfo);
    applySettings((actionInfo.payload && actionInfo.payload.settings) || { label: 'Custom', keys: [], focus: true });
    bindUi();

    try {
      ws = new WebSocket('ws://127.0.0.1:' + inPort);
    } catch (err) {
      setStatus('Could not connect to Stream Controller.', 'error');
      return;
    }
    ws.onopen = function () {
      ws.send(JSON.stringify({ event: registerEvent, uuid: uuid }));
      if (dirty) saveNow();
    };
    ws.onmessage = function (event) {
      let data;
      try { data = JSON.parse(event.data); } catch (_) { return; }
      if (!data) return;
      if (data.event === 'didReceiveSettings') {
        const settings = (data.payload && data.payload.settings) || {};
        if (recording) { state.focus = settings.focus !== false; syncFocus(); return; }
        applySettings(settings);
      } else if (data.event === 'sendToPropertyInspector') {
        const payload = data.payload || {};
        if (payload.type === 'custom-state' && payload.settings) {
          if (recording) { state.focus = payload.settings.focus !== false; syncFocus(); return; }
          applySettings(payload.settings);
        }
      }
    };
    ws.onerror = function () {
      setStatus('Connection to Stream Controller failed.', 'error');
    };
    ws.onclose = function () {
      setStatus('Connection to Stream Controller closed.', 'error');
    };
  };
})();
