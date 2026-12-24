# Install Codex Extras

The launcher reads the installed app and serves locally generated JavaScript through a private DevTools pipe. The signed installation stays intact. To bypass the wrapper, quit the app completely and open its original shortcut.

## Install on macOS

You need ChatGPT at `/Applications/ChatGPT.app`, Node.js 18 or newer and Xcode Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
./install.sh
```

Open **Codex Extras** from Spotlight or `~/Applications`. If ChatGPT is running, the launcher may offer to quit and reopen it. To update, run `git pull --ff-only` and `./install.sh` from the checkout, then use the launcher at your next start.

[Customize your icons and wallpaper](appearance.md)

## Install on Windows

Use the Microsoft Store **OpenAI.Codex** package, Python 3, Node.js 18 or newer and Windows PowerShell 5.1 with the Appx module. Run as your normal user.

```powershell
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-windows.ps1
```

Quit Codex completely and start **Codex More Details** from the desktop or Start menu. The launcher preserves Store package identity and stops if compatibility checks fail. See the [Windows guide](../WINDOWS-README.txt) for details.

## Compatibility and troubleshooting

- The patch targets ChatGPT 26.1212, 26.1215 and 26.1218. App updates can change internal code or sidebar markup. The macOS installer checks patch compatibility before installing. An existing macOS launcher can keep appearance settings running if a later patch fails. After an app restart or update, reopen through the launcher.
- Patch generation passed with ChatGPT 26.1215.61830 and 26.1218.42203 on macOS. Sidebar and split-pane layout checks use Chromium fixtures. The docked Quick Chat reply was observed with ChatGPT 26.1218.51550 on macOS. The follow-up fix for the empty floating frame was tested in Chromium. The current patcher has yet to be tested on Windows. The earlier Windows build was tested with Store package 26.1007.2314.0.
- Check `launcher.log` in `~/Library/Application Support/codex-more-details/` on macOS or `Documents\Codex\Tools\codex-more-details` on Windows. If Node moves on macOS, rerun `./install.sh` to update its saved path.
- Run `node --test sidebar-artwork.test.mjs wallpaper.test.mjs` from the checkout. Set `CHROME_BIN` to a Chromium executable to include browser fixtures.

## Uninstall

Back up any custom artwork and mappings first. The uninstaller removes the launcher and its support folder. Quit ChatGPT to end the running patch.

On macOS, run `./uninstall.sh` from the checkout. On Windows, quit Codex and run the installed uninstaller.

```powershell
$patchDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Codex\Tools\codex-more-details'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$patchDir\uninstall-windows.ps1"
```

[Back to Codex Extras](../README.md)
