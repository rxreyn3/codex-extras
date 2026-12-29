# Install Codex Extras

The launcher reads the installed app and serves locally generated JavaScript through a private DevTools pipe. The signed installation stays intact. To bypass the wrapper, quit the app completely and open its original shortcut.

## Install on macOS

You need ChatGPT at `/Applications/ChatGPT.app`, Node.js 18 or newer and Xcode Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
./install.sh
```

## Launch Codex Extras

Quit ChatGPT with **⌘Q** if it’s open. Press **⌘Space**, type **Codex Extras** and choose <img src="codex-extras.png" width="24" alt="blue launcher icon"> **Codex Extras**. Press **Return**. If you see a **Quit and Reopen** prompt, choose it to restart ChatGPT with the extras.

The launcher runs in the background. ChatGPT opens in front and has the only Dock icon. Each time you quit ChatGPT, start it again through **Codex Extras** to enable the extras.

If Spotlight hasn’t indexed the launcher yet, press **⇧⌘G** in Finder, enter `~/Applications` and double-click **Codex Extras**. You can also launch it from Terminal.

```bash
open "$HOME/Applications/Codex Extras.app"
```

## Update

Run `git pull --ff-only` and `./install.sh` from the checkout, then quit ChatGPT and open **Codex Extras** again.

[Customize your icons and wallpaper](appearance.md)

## Compatibility and troubleshooting

- The patch targets ChatGPT 26.1212, 26.1215 and 26.1218. App updates can change internal code or sidebar markup. The macOS installer checks patch compatibility before installing. An existing macOS launcher can keep appearance settings running if a later patch fails. After an app restart or update, reopen through the launcher.
- Patch generation passed with ChatGPT 26.1215.61830 and 26.1218.42203 on macOS. Sidebar and split-pane layout checks use Chromium fixtures. The docked Quick Chat reply was observed with ChatGPT 26.1218.51550 on macOS. The follow-up fix for the empty floating frame was tested in Chromium.
- ChatGPT **26.1218.102019 (49173)**: the existing patch generates and passes syntax checks for all six patched chunks. The Work selection toolbar and all three docked Quick Chat hosts, including the Recents markers, are still patched. The sidebar and split-pane selectors are still present. The Dot wallpaper was verified in the running app; live Quick Chat behavior on this build has not yet been rechecked.
- Check `launcher.log` in `~/Library/Application Support/codex-more-details/`. If Node moves on macOS, rerun `./install.sh` to update its saved path.
- Run `node --test *.test.mjs` from the checkout. Set `CHROME_BIN` to a Chromium executable to include browser fixtures.
- Run `python3 -m unittest -v test_more_details_patch.py` for the Python patch tests. To check a newly installed app against the full feature set (including the experimental Work toolbar, docking, and Recents markers), run `CODEX_EXTRAS_TEST_APP=/Applications/ChatGPT.app python3 -m unittest -v test_more_details_patch.py`. This is a read-only bundle check; it does not launch or modify ChatGPT. Older builds that intentionally use the floating fallback may fail this full-feature check.

## Uninstall

Back up any custom artwork and mappings first. The uninstaller removes the launcher and its support folder. Quit ChatGPT to end the running patch.

Run `./uninstall.sh` from the checkout. Your Wallpapers folder stays in Pictures.

[Back to Codex Extras](../README.md)
