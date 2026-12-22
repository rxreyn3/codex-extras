# ChatGPT More Details

[Mygod’s original project](https://github.com/Mygod/codex-more-details) restores **More details** in the Codex text-selection menu and adds a keyboard shortcut for Quick Chat. It works around [openai/codex#52483](https://github.com/openai/codex/issues/52483). The original repository is archived.

## What’s different in this fork?

- **Newer desktop builds.** The patcher handles ChatGPT 26.1212 and 26.1215. Patch generation was verified on macOS. These changes haven’t been tested on Windows. For 26.1209, use [the original version](https://github.com/Mygod/codex-more-details/tree/81b2efd58187fda4707784a6c7e1aea7c77a4f80).
- **Optional wallpaper on macOS.** One local image spans the sidebar, main chat and side chat. It’s dimmer behind the sidebar so chat titles stay readable. The launcher follows [the wallpaper configuration file](#ghostty-wallpaper-on-macos) and updates the image when the file changes. Without that file, you get the usual More details experience.
- **Optional sidebar artwork on macOS.** Use local SVG and PNG files for project rows and custom section headings. Edits take effect while the wrapper is running.
- **Appearance settings can work independently.** If a desktop update breaks the More details patch, the macOS launcher warns you and keeps your configured appearance settings running.

[Install on macOS](#macos-installation) · [Install on Windows](#windows-installation) · [See the compatibility changes alone](https://github.com/Mygod/codex-more-details/compare/main...ryan-reynoldss:codex-more-details:compat/chatgpt-26.1215)

To install the compatibility fix without any wallpaper code, use this clone command in place of the one in either installation section. Then continue from `cd codex-more-details`.

```sh
git clone --branch compat/chatgpt-26.1215 https://github.com/ryan-reynoldss/codex-more-details.git
```

> **Not affiliated with OpenAI.** This is an unofficial, community workaround, not endorsed or supported by OpenAI. Generated app bundles are kept on your own computer and are not distributed in this repository. The signed app installation is never modified.

## Windows installation

Requires the Microsoft Store **OpenAI.Codex** package, Python 3, Node.js 18 or later, and Windows PowerShell 5.1 with the Appx module. Run the installer as your normal user. It supports the Codex app that is now branded ChatGPT; the separate legacy `OpenAI.ChatGPT-Desktop` package is not a target.

```powershell
git clone https://github.com/ryan-reynoldss/codex-more-details.git
cd codex-more-details
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-windows.ps1
```

Quit Codex completely, then open **Codex More Details** from the desktop or Start menu. Select text in a Codex response and choose **More details**. **Ctrl+Shift+Space** toggles Quick Chat while the app is focused; Alt+Space remains available for the Windows system menu.

The installer validates the patch before installing scripts under your Windows Documents folder at `Codex\Tools\codex-more-details`. It creates separate shortcuts. Opening the original Codex shortcut starts the app without this workaround. An already-running Codex session is left running; the launcher tells you to quit it first.

The Windows launcher preserves the Store package identity using `Invoke-CommandInDesktopPackage -PreventBreakaway`, verifies that identity, and substitutes the patched bundles over a private DevTools pipe. It does not open a TCP debugging port. It checks cached bundle hashes and regenerates the patch when the app version or patch generator changes. If compatibility checks fail, it stops and tells you to use the original shortcut.

### Windows validation and limitations

The patcher was rewritten for the rspack bundle that ChatGPT ships from 26.1029, and the rewrite **hasn't been tested on Windows**. The earlier version was tested on Store package **26.1007.2314.0**, desktop **26.1007.21434**, with Python 3.11 and Node.js 22. Both generated bundles passed `node --check`. An isolated, signed-out app loaded both patched bundles and evaluated the restored `__qcMDRun` and `__qcCan` exports. The launcher also verified its Store package identity.

The signed-in selection-to-Quick-Chat interaction has **not yet been verified**. Quick Chat still depends on the app's existing capability checks. Other Windows versions, architectures, and later app builds have not been tested.

For logs, open `launcher.log` in the installation folder. To recheck patch compatibility without starting the app:

```powershell
$patchDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Codex\Tools\codex-more-details'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$patchDir\launch-windows.ps1" -CheckOnly
```

To uninstall, quit Codex and run:

```powershell
$patchDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Codex\Tools\codex-more-details'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$patchDir\uninstall-windows.ps1"
```

This removes the workaround and its shortcuts. The original app and its chats are unaffected. See [WINDOWS-README.txt](WINDOWS-README.txt) for a compact reference.

## What it restores

In 26.1002, selecting text in a Codex conversation offered **More details**. It opened Quick Chat and asked "Tell me more about this", with the selection and the message it came from attached as a targeted reply and the Codex thread as context. 26.1007 still has the button in its shared selection menu, but the Codex conversation view no longer passes it a handler, and the helper that started Quick Chat from selected text is gone. 26.1007 also removed the standalone Quick Chat window.

With this patch:

- **More details** is back in the Codex selection menu and behaves like 26.1002. It opens the in-window Quick Chat panel.
- **⌘⇧Space** toggles the Quick Chat panel. **⌥Space** also works if you clear ChatGPT's global "Toggle Mini" shortcut, which otherwise takes that key first.

## macOS requirements

- macOS, with the ChatGPT desktop app at `/Applications/ChatGPT.app`
- Xcode Command Line Tools (`xcode-select --install`), for `cc` and `/usr/bin/python3`
- Node.js 18 or later (for example `brew install node`)

## macOS installation

```bash
git clone https://github.com/ryan-reynoldss/codex-more-details.git
```

```bash
cd codex-more-details && ./install.sh
```

Then start ChatGPT with **ChatGPT More Details**, which is in `~/Applications` and findable in Spotlight. Put it in your Dock in place of ChatGPT. If ChatGPT is already running without the patch, the launcher offers to quit and reopen it.

`install.sh` checks the requirements, does a dry run to confirm the patch applies to your ChatGPT version, compiles a small helper, and then installs:

- `~/Library/Application Support/codex-more-details/`: the scripts, the helper, the patch cache and `launcher.log`
- `~/Applications/ChatGPT More Details.app`: a small AppleScript launcher

If a check, the dry run or the compile fails, nothing is installed. To use a specific Node.js, run `NODE=/path/to/node ./install.sh`. The Node.js path is saved at install time, so re-run `install.sh` if it moves (for example after switching versions with nvm). Re-running `install.sh` is also how you update.

### Ghostty wallpaper on macOS

If `~/.config/ghostty-wallpapers/wallpaper.conf` exists at launch, the launcher follows its quoted `background-image` path. It displays a local JPEG, PNG or WebP as one continuous image across the window, centered and cropped to fill. The sidebar shows it at 10% opacity and both chats at 18%. Changes to the file take effect without restarting. Ghostty itself can be closed.

If you already use a wallpaper rotator that writes this file, no setup is needed. Otherwise create the directory and file above and add one line with an absolute path to your own image.

```ini
background-image = "/absolute/path/to/wallpaper.jpg"
```

Open **ChatGPT More Details** after creating the file. To disable wallpaper, move the file aside and relaunch. If Ghostty also uses that file, moving it affects Ghostty too.

Run `node --test wallpaper.test.mjs` to test file changes and page selection. Set `CHROME_BIN` to a Chromium executable to include the split-pane layout test.

### Sidebar artwork on macOS

Run `./install.sh` to update the wrapper and install the icon libraries and two sample images in its `sidebar-artwork` folder. This step can run while ChatGPT is open. The next time you start **ChatGPT More Details**, it will pick up the new code.

To opt in, copy the example to `icons.json` and open it in your editor.

```sh
cd "$HOME/Library/Application Support/codex-more-details/sidebar-artwork"
cp -n icons.example.json icons.json
open -e icons.json
```

Replace the example names with the exact sidebar labels you want to decorate.

```json
{
  "enabled": true,
  "projectNames": { "Orbit Workshop": "orbit.svg" },
  "sectionNames": { "Beacon Notes": "beacon.png" }
}
```

Add your own square SVG or transparent PNG files to the same folder and use their filenames in the mapping. Each image can be up to 256 KiB. Project artwork uses the existing 16 px icon slot at rest. Artwork stays visible on mouseover unless Codex swaps the slot for a disclosure control. Keyboard focus restores the native slot. The 14 px section artwork sits before the heading inside the original toggle.

Names are case-sensitive and include any leading emoji. If a name matches multiple rows or headings in the sidebar, the name mapping is skipped. For duplicates or mappings that should survive a rename, use `projectIds` or `sectionIds` instead. In the app's element inspector, the project row exposes `data-app-action-sidebar-project-id`. For a custom section, use the outer container's `data-sidebar-project-container-id` value, including the `custom:` prefix. An ID mapping takes precedence over a name mapping for the same row.

For automatic assignment, set `"automatic": true` alongside `"enabled": true`. The bundled icons are ready to use. Put project SVGs named `devicon-*.svg` and section SVGs named `lucide-*.svg` in the artwork folder. Use letters, digits, dots and hyphens in filenames. The wrapper uses the first 32 matching files per family in alphabetical order. The installer includes seven recolored [Devicon](https://github.com/devicons/devicon) project icons and five recolored [Lucide](https://github.com/lucide-icons/lucide) section icons with their licenses.

When a new project or custom section appears in the sidebar, the wrapper randomly picks a local icon and saves its filename against the stable ID in `assignments.json` within a few seconds. Icons can repeat. Explicit ID and name mappings take precedence. Keep assigned files in the pool to retain their artwork. Set `"automatic": false` to show only manual mappings.

Config and artwork changes are picked up in about a second, including when you create the config while the updated wrapper is running. Set `"enabled": false` or rename `icons.json` to revert to native icons. A missing or malformed config restores the native sidebar. A missing or undecodable image leaves its row native. The wrapper skips rows if their expected DOM structure changes. Images are rendered locally in Chromium's image mode, which disables SVG scripts and external resources. Reinstalling preserves the active config and artwork files. Uninstalling removes the support folder, including its artwork.

The sidebar structure was checked against ChatGPT 26.1215.61830. Run `node --test sidebar-artwork.test.mjs wallpaper.test.mjs` for the file and reload checks. Set `CHROME_BIN` to a Chromium executable to check the layout and controls in browser fixtures.

## macOS uninstall

```bash
./uninstall.sh
```

This removes the support folder and the launcher. ChatGPT itself was never changed, so there is nothing else to undo. If ChatGPT is running with the patch, it stays patched until you quit it.

## How the macOS launcher works

1. **ChatGPT More Details.app** runs `launch.sh` in the background.
2. **`launch.sh`** reads ChatGPT's version. The first time it sees a version (or a changed patch script), it runs `more_details_patch.py` and caches the result. If ChatGPT is already running unpatched, it then offers to quit and reopen it.
3. **`more_details_patch.py`** reads the webview chunks it needs out of `webview.asar` (falling back to `app.asar`), read-only. Since 26.1029, ChatGPT ships an rspack bundle: each chunk is a table of functions, one per source module, and Node imports the chunks the patcher needs to get exact module boundaries. The patcher finds the code by its structure instead of by minified names, reaches other modules through the app's own module loader and their export maps, adds the More details handler and the shortcut, and checks every patched chunk with `node --check`. If any pattern doesn't match, it fails and writes nothing.
4. **`inject.mjs`** starts ChatGPT with `--remote-debugging-pipe`. This speaks the DevTools protocol over a private pipe that only the launcher holds, with no TCP port opened. It auto-attaches to each new page and holds it before any script runs (`waitForDebuggerOnStart`). It then intercepts responses for the patched chunks (Fetch interception at the Response stage) and serves the patched copies instead.
5. **`spawn_disclaim`** starts ChatGPT as its own "responsible process", so macOS privacy permissions (microphone, screen recording and so on) and your existing grants apply to ChatGPT rather than to the launcher.

**Why not just edit the app?** 26.1007's Electron reads the `app.asar` integrity hash through the code signature, so any edit to the bundle crashes the app at launch. Re-signing it would drop OpenAI's restricted entitlements. Serving patched files at runtime avoids both problems.

## macOS limits

- **The shortcut only works while ChatGPT is frontmost.** 26.1007 removed the standalone Quick Chat window from the main process, so it can't be a global shortcut.
- **You must launch ChatGPT with "ChatGPT More Details".** Opening ChatGPT any other way (its own icon, Spotlight, a login item) starts it unpatched. The same goes for ChatGPT restarting itself, for example to install an update: quit it and reopen it with the launcher.
- **Updates are handled automatically, or fall back to unpatched.** After a ChatGPT update, the next launch re-patches the new version. If OpenAI has changed the code enough that the patch no longer matches, you get a notification. The macOS launcher keeps configured appearance settings running. Otherwise ChatGPT opens normally.
- **Tested on macOS with ChatGPT 26.1212.21740 (41015), 26.1212.42035 (42895) and 26.1215.22330 (43690).** Use a matching earlier patcher for older builds.
- On each build, all five generated chunks passed `node --check`. An isolated launch served the Quick Chat state module and one panel host. The signed-in selection menu and live Quick Chat reply remain unverified. On 26.1215.61830 (46709), the launcher also confirmed the wallpaper style loaded. The split-pane layout test uses a browser fixture.

## macOS troubleshooting

Check `~/Library/Application Support/codex-more-details/launcher.log`. It records the minified names the patch resolved, any patch error, and each time a patched file was served.

## Files

| File | Purpose |
| --- | --- |
| `more_details_patch.py` | Generates the patched bundles from your ChatGPT installation (`--emit DIR`) |
| `inject.mjs` | Launches ChatGPT over a DevTools pipe and serves the patched bundles |
| `sidebar-artwork.mjs` | Loads local mappings and decorates matching sidebar rows |
| `wallpaper.mjs` | Watches the local image selection and applies the wallpaper to the desktop workspace |
| `spawn_disclaim.c` | Helper that makes ChatGPT the responsible process for privacy permissions |
| `launch.sh.in` | Template for the launcher script; `install.sh` fills in the paths |
| `install.sh`, `uninstall.sh` | Set up and remove the launcher and support folder |
| `install-windows.ps1`, `uninstall-windows.ps1` | Set up and remove the Windows launcher and shortcuts |
| `launch-windows.ps1` | Validate the Windows patch cache and launch with Store package identity |
| `WINDOWS-README.txt` | Windows usage and removal reference |
