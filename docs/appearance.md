# Customize Codex on macOS

[Install the launcher](setup.md) first. Both features are optional.

## Sidebar icons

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

## Wallpaper

Create `~/.config/ghostty-wallpapers/wallpaper.conf` before launch with a quoted absolute path to a JPEG, PNG or WebP.

```ini
background-image = "/absolute/path/to/wallpaper.jpg"
```

The image fills the window at 10% opacity behind the sidebar and 18% behind chats. The launcher watches the config file, so an existing Ghostty wallpaper rotator works too. Ghostty can be closed. To disable wallpaper, move the config aside and relaunch. Moving a shared config also affects Ghostty.

[Back to Codex Extras](../README.md)
