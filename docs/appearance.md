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

On macOS, the installer creates **Pictures → Codex Extras → Wallpapers** in your home folder. In Finder, press **⌘ Shift G** and paste `~/Pictures/Codex Extras/Wallpapers` to open it.

- **One image** stays in place. Use a JPEG, PNG or WebP directly in the folder.
- **Several images** rotate in filename order every 30 minutes while Codex Extras is running. Each launch starts with the first file.
- **An empty folder** uses the standard background unless you already have the Ghostty setup below.
- **Turn off wallpaper** by creating an empty file named `off.txt` in the folder. Remove it to resume.

Adding or removing files takes effect in about a second. The image spans the window at 10% opacity behind the sidebar and 18% behind chats, including the main conversation with your Dot (such as Nugget). Message bubbles and composer controls keep their normal backgrounds. Dots use the same wallpaper folder, rotation and off switch; no separate setup is needed. Uninstalling leaves your pictures in place.

### Optional Ghostty sync

With the folder empty, Codex Extras follows changes to `~/.config/ghostty-wallpapers/wallpaper.conf`. It reads a quoted absolute path such as `background-image = "/absolute/path/to/wallpaper.jpg"`. Ghostty can be closed. Adding a local wallpaper or using `off.txt` overrides sync without changing Ghostty.

[Back to Codex Extras](../README.md)
