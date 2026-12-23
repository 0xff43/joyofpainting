# Image Color Picker

A GTK 4 / libadwaita desktop color picker written in Python with Pillow and Cairo. Open an image, inspect pixels with a toggleable circular zoom loupe, copy hex codes to the clipboard, and reuse recent swatches.

## Features

- **Image file picker:** Open local PNG, JPEG, and WebP images via `Gtk.FileDialog`.
- **Accurate pixel sampling:** Maps clicks inside `Gtk.Picture` to the underlying image coordinates while accounting for aspect-ratio scaling and alignment offsets.
- **Circular zoom loupe:** Nearest-neighbor magnified overlay with a pixel highlight box around the hovered pixel.
- **Toggleable zoom:** Switch in the header bar or press `Ctrl+Z` to enable/disable the loupe.
- **Color inspector & clipboard:** Displays the active color swatch, Hex, and RGB values, copies Hex with toast feedback, and keeps up to 8 recent picks (clicking a swatch restores it).

## Dependencies

Because PyGObject binds to system GNOME libraries, install the GTK 4, libadwaita, and introspection packages through your OS package manager:

- **Ubuntu / Debian**
  ```bash
  sudo apt update
  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 python3-pil

- **Fedora**
  ```bash
  sudo dnf install python3-gobject gtk4 libadwaita python3-pillow

<img src="assets/demo.png" alt="Image Color Picker screenshot" width="720">
