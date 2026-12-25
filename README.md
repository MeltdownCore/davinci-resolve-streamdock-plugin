# DaVinci Resolve Shortcuts — Stream Controller / Stream Dock plugin

A free, installable plugin that turns a Soomfon Stream Controller (CN001 / 15-key Stream Dock, XF-CN001_2E0B) — or any other 15-key Stream Dock deck — into a one-touch DaVinci Resolve shortcut pad.

It includes **475 shortcut tiles across 8 pages** plus a **Custom Shortcut** key that can record any other Resolve shortcut you need. All key artwork is generated locally by this project.

![Deck preview](preview/device-preview.png)

![Key tile samples](preview/key-tiles.png)

## What you get

| Page | Keys | Focus |
| --- | ---: | --- |
| Global | 78 | Page switching, project actions, playback, marking, navigation, viewers |
| Media | 11 | Import, bins, source viewer, metadata |
| Cut | 33 | Fast cutting, smart insert, trim, speed and timeline tools |
| Edit | 156 | Razor, ripple/roll/slip/slide, insert/overwrite/append, selection, markers, flags, track locks, destinations, auto select, track on/off |
| Fusion | 70 | Tools, viewers, nodes, splines, keyframes, masks, transforms |
| Color | 80 | Nodes, panels, stills, memories, tracking, qualifiers, windows |
| Fairlight | 41 | Clips, ranges, fades, track height, navigation, track groups |
| Deliver | 6 | Render range, render in/out, previous/next clip, export timeline |
| Custom Shortcut | any | Record your own keys, label the key, and reuse it on as many tiles as you like |

Total: **476 actions** (475 built-in shortcut keys + 1 Custom Shortcut action).

Each key face shows the shortcut, its page and its key combination. Every tile also has its own icon chip, background pattern, glow position and shade of its page colour, so keys on the same page are easy to tell apart.

The plugin also includes:

- A generated plugin icon and category icon.
- A **Property Inspector** panel (click a key in Stream Controller) that shows the Windows and macOS keys, a short note, and a **Bring DaVinci Resolve to the front** switch.
- A **Custom Shortcut** recorder that captures keys directly from your keyboard, saves a label, and redraws the key face as an SVG.
- A small icon strip and matching colours for every Resolve page.

## Requirements

- Stream Controller / Stream Dock software **3.10.188.226 or newer** with Node.js plugin support (Windows 10/11 or macOS 11+). On macOS, use the newest Stream Controller release so its built-in Node.js 20 runtime is available.
- DaVinci Resolve (free or Studio) installed and running while you use the keys.
- **No npm packages or extra runtime are needed** — the plugin uses the built-in Node.js 20 runtime of Stream Controller (manifest Nodejs version `20`).

## Install

> Close Stream Controller completely before installing. The plugin list, code and images are loaded only when the app starts.

### Windows (automatic)

1. Double-click **`install.bat`** in this folder.
2. When it finishes, open Stream Controller again.
3. Look for the **DaVinci Resolve** category in the action list and drag keys onto your deck.

`install.bat` copies `release\DaVinci-Resolve-Shortcuts.zip` into:

```text
%APPDATA%\HotSpot\StreamDock\plugins\
```

The installed plugin folder is:

```text
%APPDATA%\HotSpot\StreamDock\plugins\com.freebuff.streamdock.davinci.sdPlugin\
```

### macOS (automatic)

1. Double-click **`install-mac.command`** in this folder.
   - If macOS says it cannot open the file, right-click it, choose **Open**, then confirm **Open**.
   - If it is not executable, open Terminal in this folder and run `chmod +x install-mac.command` once.
2. Open Stream Controller again.
3. Grant the permissions described under [macOS permissions](#macos-permissions) when macOS asks.
4. Look for the **DaVinci Resolve** category and drag keys onto your deck.

The plugin is installed to:

```text
~/Library/Application Support/HotSpot/StreamDock/plugins/com.freebuff.streamdock.davinci.sdPlugin/
```

### Manual install (any system)

1. Unzip `release/DaVinci-Resolve-Shortcuts.zip`.
2. Copy the extracted folder `com.freebuff.streamdock.davinci.sdPlugin` into the plugins folder:
   - Windows: `%APPDATA%\HotSpot\StreamDock\plugins\`
   - macOS: `~/Library/Application Support/HotSpot/StreamDock/plugins/`
3. Restart Stream Controller.

`release/com.freebuff.streamdock.davinci.sdPlugin` is the same archive with the official store/upload file name (ZIP content, no extension). Use the `.zip` for normal installing.

## Using the keys

1. Open the **DaVinci Resolve** category in the Stream Controller action list.
2. Drag a shortcut tile such as **Global · Save Project** or **Edit · Razor** onto a deck key.
3. Press the key. By default the plugin brings the DaVinci Resolve window to the front, waits a moment, then sends the shortcut.
4. Click the key in Stream Controller to open its settings panel. You can turn **Bring DaVinci Resolve to the front** off if you want keys to go to whichever app is active.
5. With **Bring DaVinci Resolve to the front** on (the default), a closed Resolve window or a blocked key send makes the key flash a red alert instead of acting on another app. When the option is off, the plugin sends keys to whichever app is active and does not check for Resolve. Errors are written to the plugin log (see [Troubleshooting](#troubleshooting)).

### Custom Shortcut key

Use **Custom Shortcut** for shortcuts that are not in the built-in list — for example a command that has no default key, a shortcut you changed in Resolve's Keyboard Customization window, a version-specific shortcut, or a Fairlight/Deliver command that varies between releases.

1. Drag **Custom Shortcut** onto a key.
2. Click the key in Stream Controller to open its panel.
3. Type a **Key label** (up to 18 characters). If you leave it as `Custom`, the recorded combination becomes the label.
4. Click **Record shortcut**, then press the keys you want (for example `Ctrl` + `Shift` + `M`).
   - Press **Esc** to cancel recording.
   - You can record a single key, or up to three modifiers plus one main key.
   - Supported main keys: letters, numbers, `F1`–`F20`, arrows, `Space`, `Enter`, `Tab`, `Backspace`, `Delete`, `Insert`, `Home`, `End`, `PageUp`, `PageDown`, numpad keys, and common symbol keys.
5. The labels and keycaps update on the key face immediately. Add more Custom Shortcut keys for other shortcuts.

The **Clear** button removes the recorded keys. The key face then shows "Set keys in panel" until you record a new shortcut. With **Bring DaVinci Resolve to the front** on, a Custom Shortcut key shows a red alert when Resolve is not running; with the option off, it sends its keys to the active app.

## Platform notes

### Windows

- The plugin uses a hidden PowerShell helper (`plugin/keybridge.ps1`) to find the `Resolve` process, bring its main window to the front, and send keys with `keybd_event`.
- It tries several ways to focus Resolve (window activation, restoring a minimised window, thread input attachment, and an Alt-key unlock). Some systems still block focus changes; press the key again or click Resolve once if that happens.
- If DaVinci Resolve is running **as administrator**, run Stream Controller as administrator too. Windows blocks a normal-privilege app from sending keys to an elevated app.
- Key faces and labels show Windows keys (`Ctrl`, `Alt`, `Backspace`, `Delete`).

### macOS

- DaVinci Resolve is activated through AppleScript; keys are sent through **System Events** with `osascript`.
- Key faces still show Windows labels, but the plugin sends the macOS equivalents: `Ctrl` → `Cmd`, `Alt` → `Option`, `Backspace` → `Delete`, `Delete` → `Fwd Delete`.
- Custom shortcuts recorded on macOS use the physical modifiers you pressed (`Control`, `Option`, `Shift`, `Command`).

#### macOS permissions

Open **System Settings → Privacy & Security** and allow Stream Controller (it may appear as **StreamDock**):

1. **Accessibility** — turn it on so the plugin can send key codes through System Events.
2. **Automation** — allow Stream Controller to control **System Events** and **DaVinci Resolve**.

If a permission is missing, macOS blocks the key and, with Resolve focus on, the key shows a red alert. The plugin log explains what was blocked. Quit and reopen Stream Controller after changing permissions.

## Shortcut coverage and accuracy

The catalogue contains shortcuts that could be checked against DaVinci Resolve 20 documentation and public, manual-backed shortcut references:

- **475 default shortcuts** are included across the Global, Media, Cut, Edit, Fusion, Color, Fairlight and Deliver pages. This includes track destinations, Auto Select, track locks, Enable/Disable Video Track and Add Flag on the Edit page.
- The catalogue is not a complete list of every command in DaVinci Resolve. It contains the single key-press shortcuts that could be checked against Resolve's documentation and manual-backed shortcut references. Commands without a default shortcut, mouse-only actions, and other commands that could not be checked are left for **Custom Shortcut**.
- Every shortcut is stored with a Windows combination and a macOS conversion. Two keys that have no macOS equivalent are handled explicitly (`Backspace` → Delete, `Delete` → Forward Delete).
- A few commands differ between Resolve versions or conflict between public references — especially some Fairlight track mute/solo/arm buttons and some Deliver render commands. These are left out on purpose rather than guessing. Use a **Custom Shortcut** key for them.
- If your version, keyboard layout or custom keymap uses a different combination, record that combination with **Custom Shortcut**. Setting a key in Resolve's **Keyboard Customization** window keeps your custom shortcut in Resolve; the plugin only sends the keys. Custom Shortcut keys can be added as many times as you like, so any missing command can still get its own deck key.

Shortcut names are prefixed with their page (`Global · …`, `Edit · …`) so the action list stays readable. The same shortcut may appear on more than one page where it is useful in several contexts.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Plugin is not in the action list | Confirm the folder is named `com.freebuff.streamdock.davinci.sdPlugin`, contains `manifest.json`, and sits inside `plugins` (not another subfolder). Quit Stream Controller fully — including its tray/menu-bar icon — and reopen it. |
| Key shows a red alert and nothing happens | With **Bring DaVinci Resolve to the front** on, make sure DaVinci Resolve is running. On Windows, run Stream Controller at the same privilege level as Resolve (both normal or both as administrator). On macOS, grant Accessibility and Automation permissions. If the option is off, keys go to the active app; turn it on to target Resolve. |
| Resolve does not come to the front | Leave **Bring DaVinci Resolve to the front** on and press the key again. Some window managers block focus stealing; clicking Resolve once and pressing the key again also helps. You can turn the option off to send keys only to the active window. |
| Key sends the wrong key | Check which keyboard layout and Resolve version you use. Use Resolve's **Keyboard Customization** window to see the current shortcut, then bind a **Custom Shortcut** key to it. |
| Custom key shows "Set keys in panel" | Open the key's settings panel and record a shortcut. The key needs at least one main key before it can send anything. |
| Nothing works after a Stream Controller update | Updates can reset the plugins folder or cache. Run `install.bat` / `install-mac.command` again and restart the app. |
| Need details | Read the plugin log at `com.freebuff.streamdock.davinci.sdPlugin/plugin/log/plugin.log` inside the installed plugin folder. |

## Files and rebuilding

```text
release/
  DaVinci-Resolve-Shortcuts.zip            installable ZIP (extract into the plugins folder)
  com.freebuff.streamdock.davinci.sdPlugin official store-style archive (same ZIP bytes)
com.freebuff.streamdock.davinci.sdPlugin/  built, ready-to-copy plugin folder
install.bat                                Windows installer
install-mac.command                        macOS installer
preview/                                   device mock-up and key tile samples
src/plugin/                                hand-written backend, PowerShell helper and Property Inspectors
data/                                      shortcut catalogue source (JSON per page)
assets/                                    generated plugin icon master and preview
tools/                                     catalogue model, Pillow renderer and build script
```

To rebuild the plugin after editing the catalogue or runtime:

```bash
python tools/build.py
```

The build needs Python 3.11+ with Pillow; the key artwork uses Segoe UI fonts from Windows. The build regenerates the bundle, previews and both release archives, then validates the manifest and archive layout.

## Notes

- This is a community plugin. It is not affiliated with or endorsed by Blackmagic Design, Soomfon, Mirabox, HotSpot or Elgato.
- DaVinci Resolve and Fusion are trademarks of Blackmagic Design Pty. Ltd. Stream Dock and Stream Controller are products of their respective owners.
- The plugin is free to use, change and share. No network access is used at runtime; the plugin only talks to Stream Controller on `127.0.0.1`.
- Testing in this build: the Windows backend, PowerShell key helper, Property Inspectors, installers and archive were checked with test tools and mock Stream Controller messages. The plugin was not loaded by the real Stream Controller app, no key press was observed in a running DaVinci Resolve window, and the macOS key sender was not run on a Mac. After installing, try one key in Resolve first; if it fails, read the plugin log.
