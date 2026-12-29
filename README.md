<p align="center">
  <img src="docs/codex-extras.png" width="116" alt="">
</p>

<h1 align="center">Codex Extras</h1>

<p align="center">
  Ask about a line in a reply, give each project an icon, and bring your wallpaper into Codex.<br>
  An unofficial macOS launcher for ChatGPT Desktop.
</p>

<p align="center">
  <a href="docs/setup.md#install-on-macos"><strong>Install and launch on macOS</strong></a> &nbsp; · &nbsp;
  <a href="docs/appearance.md">Customize your workspace</a>
</p>

## Ask about a passage

Select text in a Codex reply and choose **More details**.

![An arrow points to More details above the highlighted passage about sunlight](docs/more-details.png)

Quick Chat uses the selection and its source message to explain the passage while you keep your place in the main chat.

![The sunset conversation stays on the left while Quick Chat explains it on the right](docs/quick-chat.png)

On supported macOS builds, Quick Chat opens in a **right-hand tab** alongside your other side chats. Choose **More details** again to bring it back. Close the tab with **×**. If the app cannot open the tab, Quick Chat falls back to the floating window.

Toggle Quick Chat with <kbd>⌘</kbd> <kbd>Shift</kbd> <kbd>Space</kbd> while the app is focused.

To find a Quick Chat later, look for the **mint lightning bolt** in Recents. The marker stays with the chat if you rename it. Codex Extras remembers up to 200 conversation IDs on this Mac for chats started through **More details**. Older chats aren’t marked retroactively.

![Example of a Quick Chat in Recents with a mint bolt and a teal fade beside Sunset colors explained](docs/quick-chat-recents.png)

**GPT Work (experimental)** · If the native **More details** action is absent, Codex Extras can offer it on assistant replies in a main Work chat. This shortcut sends only the highlighted passage to Quick Chat. It requires Quick Chat to be available and the conversation to allow sharing. A live Quick Chat reply was confirmed in GPT Work on macOS.

## Make it yours on macOS

![Custom section and project icons next to a wallpaper spanning the sidebar and chat](docs/appearance.png)

<p align="center">
  <a href="docs/appearance.md#sidebar-icons">
    <img src="sidebar-artwork/devicon-2.18.0-docker-77DFCD.svg" width="30" alt="Docker"> &nbsp;
    <img src="sidebar-artwork/devicon-2.18.0-git-8BD3FF.svg" width="30" alt="Git"> &nbsp;
    <img src="sidebar-artwork/devicon-2.18.0-figma-CFB7FA.svg" width="30" alt="Figma"> &nbsp;
    <img src="sidebar-artwork/devicon-2.18.0-swift-FFCC89.svg" width="30" alt="Swift"> &nbsp;
    <img src="sidebar-artwork/lucide-static-1.95.0-rocket-A3E5B5.svg" width="30" alt="Rocket"> &nbsp;
    <img src="sidebar-artwork/lucide-static-1.95.0-headphones-77DFCD.svg" width="30" alt="Headphones"> &nbsp;
    <img src="sidebar-artwork/lucide-static-1.95.0-mountain-8BD3FF.svg" width="30" alt="Mountain"> &nbsp;
    <img src="sidebar-artwork/lucide-static-1.95.0-flame-CFB7FA.svg" width="30" alt="Flame">
  </a>
</p>

**[Sidebar icons](docs/appearance.md#sidebar-icons)** · Let Codex Extras pick from 64 icons or add your own SVGs and PNGs. Automatic picks stick with each project and custom section, even after a rename.

**[Wallpaper](docs/appearance.md#wallpaper)** · Drop a JPEG, PNG or WebP into **Pictures → Codex Extras → Wallpapers**. One image spans the sidebar, chats and your Dot conversation. Add more to rotate every 30 minutes. No extra app required.

## Quick start on macOS

You'll need ChatGPT in Applications, Node.js 18 or newer, and Xcode Command Line Tools.

```bash
git clone https://github.com/rxreyn3/codex-extras.git
cd codex-extras
./install.sh
```

### Launch Codex Extras

1. If ChatGPT is open, quit it with <kbd>⌘</kbd> <kbd>Q</kbd>.
2. Press <kbd>⌘</kbd> <kbd>Space</kbd> and type **Codex Extras** in full. Searching for just “Codex” may put ChatGPT first.
3. Select <img src="docs/codex-extras.png" width="24" alt="blue icon with a turquoise >+ symbol"> **Codex Extras** and press <kbd>Return</kbd>.

ChatGPT opens in front. **Only ChatGPT appears in the Dock.** Use its Dock icon to return to the window. After you quit, launch **Codex Extras** again to keep using the extras.

If Spotlight can’t find it, run `open "$HOME/Applications/Codex Extras.app"` in Terminal. To use the standard app, quit ChatGPT and open it directly.

---

[Compatibility and troubleshooting](docs/setup.md#compatibility-and-troubleshooting) · [Uninstall](docs/setup.md#uninstall) · [MIT license](LICENSE) · [Icon credits](docs/credits.md)
