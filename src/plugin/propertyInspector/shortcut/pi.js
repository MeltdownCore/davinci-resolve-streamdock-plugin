/* Property Inspector for the built-in DaVinci Resolve shortcuts. */
(function () {
  'use strict';

  let ws = null;
  let uuid = '';
  let registerEvent = '';
  let actionInfo = null;
  let statusTimer = null;

  const $ = (id) => document.getElementById(id);

  function setStatus(text, kind) {
    const el = $('status');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'status' + (kind ? ' ' + kind : '');
    if (statusTimer) { clearTimeout(statusTimer); statusTimer = null; }
    if (text && kind !== 'error') {
      statusTimer = setTimeout(() => { if (el.textContent === text) { el.textContent = ''; el.className = 'status'; } }, 2600);
    }
  }

  function renderCaps(container, labels, mods) {
    container.textContent = '';
    if (!Array.isArray(labels) || !labels.length) {
      const ghost = document.createElement('kbd');
      ghost.className = 'ghost';
      ghost.textContent = '—';
      container.appendChild(ghost);
      return;
    }
    labels.forEach((label, i) => {
      if (i > 0) {
        const plus = document.createElement('span');
        plus.className = 'combo-plus';
        plus.textContent = '+';
        container.appendChild(plus);
      }
      const cap = document.createElement('kbd');
      cap.textContent = label;
      if (Array.isArray(mods) && mods[i]) cap.className = 'mod';
      container.appendChild(cap);
    });
  }

  function applyFocus(settings) {
    const focus = $('focus');
    if (focus) focus.checked = !(settings && settings.focus === false);
  }

  function render() {
    const catalog = window.DAVINCI_CATALOG || { actions: {}, pages: {} };
    const action = actionInfo && actionInfo.action;
    const entry = catalog.actions[action];
    const initial = (actionInfo && actionInfo.payload && actionInfo.payload.settings) || {};

    if (!entry) {
      $('name').textContent = 'Shortcut information is not available.';
      $('pageLine').textContent = '';
      setStatus('Could not read the shortcut catalogue.', 'error');
      return;
    }

    document.documentElement.style.setProperty('--accent', entry.accent || '#e6708e');
    $('badgeText').textContent = entry.badge || entry.pageLabel || 'DAVINCI RESOLVE';
    $('name').textContent = entry.name;
    $('pageLine').innerHTML = '';
    const page = document.createElement('span');
    page.textContent = entry.pageLabel + ' page';
    $('pageLine').appendChild(page);

    const tile = $('tile');
    tile.alt = entry.name;
    tile.src = '../../images/keys/' + encodeURIComponent(entry.slug) + '.png';
    tile.onerror = function () { tile.style.visibility = 'hidden'; };

    renderCaps($('winCaps'), entry.winTokens, entry.winTokens.map((t) => ['Ctrl', 'Alt', 'Shift', 'Win'].includes(t)));
    renderCaps($('macCaps'), entry.macTokens, entry.macTokens.map((t) => ['Cmd', 'Option', 'Shift', 'Ctrl'].includes(t)));

    if (entry.note) {
      $('note').textContent = entry.note;
      $('noteCard').classList.remove('hidden');
    } else {
      $('noteCard').classList.add('hidden');
    }
    applyFocus(initial);
  }

  function saveFocus(value) {
    if (!ws || ws.readyState !== 1) { setStatus('Not connected to Stream Controller yet.', 'error'); return; }
    ws.send(JSON.stringify({ event: 'setSettings', context: uuid, payload: { focus: !!value } }));
    setStatus('Saved. Keys will ' + (value ? 'focus Resolve first.' : 'go to the active app.'), 'ok');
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
    render();
    applyFocus((actionInfo.payload && actionInfo.payload.settings) || {});

    const focus = $('focus');
    if (focus && !focus.dataset.bound) {
      focus.dataset.bound = '1';
      focus.addEventListener('change', () => saveFocus(focus.checked));
    }

    try {
      ws = new WebSocket('ws://127.0.0.1:' + inPort);
    } catch (err) {
      setStatus('Could not connect to Stream Controller.', 'error');
      return;
    }
    ws.onopen = function () {
      ws.send(JSON.stringify({ event: registerEvent, uuid: uuid }));
    };
    ws.onmessage = function (event) {
      let data;
      try { data = JSON.parse(event.data); } catch (_) { return; }
      if (!data) return;
      if (data.event === 'didReceiveSettings') {
        const settings = (data.payload && data.payload.settings) || {};
        applyFocus(settings);
      } else if (data.event === 'sendToPropertyInspector') {
        const payload = data.payload || {};
        if (payload.settings) applyFocus(payload.settings);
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
