# Codex Extras

An unofficial launcher for the Codex workspace in ChatGPT Desktop. Select text in a reply and choose **More details** to ask Quick Chat about that passage. On macOS you can also give projects and sections their own icons and stretch one wallpaper across the sidebar and chats.

| Feature | macOS | Windows |
| --- | --- | --- |
| More details in the selection menu | Yes | Experimental |
| Toggle Quick Chat while the app is focused | ⌘⇧Space | Ctrl+Shift+Space |
| [Automatic sidebar icons](#sidebar-icons) and [wallpaper](#wallpaper) | Optional | Unavailable |

The launcher reads the installed app and serves locally generated JavaScript through a private DevTools pipe. The signed installation stays intact. To bypass the wrapper, quit the app completely and open its original shortcut.

## Install on macOS

You need ChatGPT at `/Applications/ChatGPT.app`, Node.js 18 or newer and Xcode Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
./install.sh
```

Open **ChatGPT More Details** from Spotlight or `~/Applications`. If ChatGPT is running, the launcher may offer to quit and reopen it. To update, run `git pull --ff-only` and `./install.sh` from the checkout, then use the launcher at your next start.

### Sidebar icons

The macOS installer includes 32 Devicon project icons and 32 Lucide section icons. Here's the full set on a dark background.

![Project and section icons in the bundled palette](icon-pool.png)

To turn on automatic icons for the first time, run this once. The command preserves an existing config.

```bash
(
  cd "$HOME/Library/Application Support/codex-more-details/sidebar-artwork" || exit 1
  if [ ! -e icons.json ]; then
    printf '%s\n' '{"enabled": true, "automatic": true}' > icons.json
  fi
  open .
)
```

If you already have `icons.json`, set both options to `true`. As each project or custom section appears, the wrapper picks randomly among the least-used icons in its library. It counts manual mappings and saved picks, including entries outside the current view. It saves automatic picks by ID in `assignments.json` so they survive renames and restarts. Adding more icons preserves existing picks.

**Use your own artwork.** Put square SVGs or transparent PNGs up to 256 KiB in the same folder. Edit `icons.json` to override individual picks. This example uses the included sample files.

```json
{
  "enabled": true,
  "automatic": true,
  "projectNames": { "Orbit Workshop": "orbit.svg" },
  "sectionNames": { "Beacon Notes": "beacon.png" }
}
```

- Names match exactly, including emoji. Duplicate names are skipped. For stable overrides, use `projectIds` or `sectionIds` instead. In the element inspector, copy the project's `data-app-action-sidebar-project-id` or the section container's `data-sidebar-project-container-id` including `custom:`. IDs take priority.
- To expand either library, add `devicon-*.svg` or `lucide-*.svg` files. Use letters, digits, dots and hyphens. The first 64 matching filenames per family in alphabetical order form the pool. Keep assigned files in the pool.
- Projects use the 16 px icon slot. Native disclosure controls and keyboard focus take priority. Sections get a 14 px icon before the heading. SVGs render as local images with scripting and external resources disabled.
- Edits reload in about a second. Set `"automatic": false` for manual mappings only or `"enabled": false` to restore native icons. Missing images, malformed config or unrecognized rows fall back to the app's artwork.

### Wallpaper

Create `~/.config/ghostty-wallpapers/wallpaper.conf` before launch with a quoted absolute path to a JPEG, PNG or WebP.

```ini
background-image = "/absolute/path/to/wallpaper.jpg"
```

The image fills the window at 10% opacity behind the sidebar and 18% behind chats. The launcher watches the config file, so an existing Ghostty wallpaper rotator works too. Ghostty can be closed. To disable wallpaper, move the config aside and relaunch. Moving a shared config also affects Ghostty.

## Install on Windows

Use the Microsoft Store **OpenAI.Codex** package, Python 3, Node.js 18 or newer and Windows PowerShell 5.1 with the Appx module. Run as your normal user.

```powershell
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-windows.ps1
```

Quit Codex completely and start **Codex More Details** from the desktop or Start menu. The launcher preserves Store package identity and stops if compatibility checks fail. See the [Windows guide](WINDOWS-README.txt) for details.

## Compatibility and troubleshooting

- The patch targets ChatGPT 26.1212 and 26.1215. App updates can change internal code or sidebar markup. The macOS installer checks patch compatibility before installing. An existing macOS launcher can keep appearance settings running if a later patch fails. After an app restart or update, reopen through the launcher.
- Patch generation passed with ChatGPT 26.1215.61830 on macOS. Sidebar and split-pane layout checks use Chromium fixtures. The signed-in Quick Chat reply flow remains unverified. The current patcher has yet to be tested on Windows. The earlier Windows build was tested with Store package 26.1007.2314.0.
- Check `launcher.log` in `~/Library/Application Support/codex-more-details/` on macOS or `Documents\Codex\Tools\codex-more-details` on Windows. If Node moves on macOS, rerun `./install.sh` to update its saved path.
- Run `node --test sidebar-artwork.test.mjs wallpaper.test.mjs` from the checkout. Set `CHROME_BIN` to a Chromium executable to include browser fixtures.

## Uninstall

Back up any custom artwork and mappings first. The uninstaller removes the launcher and its support folder. Quit ChatGPT to end the running patch.

On macOS, run `./uninstall.sh` from the checkout. On Windows, quit Codex and run the installed uninstaller.

```powershell
$patchDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Codex\Tools\codex-more-details'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$patchDir\uninstall-windows.ps1"
```

## Credits and licensing

Based on [Mygod's Codex More Details](https://github.com/Mygod/codex-more-details/tree/81b2efd58187fda4707784a6c7e1aea7c77a4f80), a workaround for [openai/codex#52483](https://github.com/openai/codex/issues/52483). That upstream revision contains no project license file. This community project is independent of OpenAI.

The bundled icons are recolored selections from [Devicon](https://github.com/devicons/devicon) ([MIT license](sidebar-artwork/devicon-2.18.0-LICENSE.txt)) and [Lucide](https://github.com/lucide-icons/lucide) ([license and attribution](sidebar-artwork/lucide-static-1.95.0-LICENSE.txt)).
