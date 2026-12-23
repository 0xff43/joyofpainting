#!/usr/bin/env python3

# SPDX-License-Identifier: GPL-3.0-or-later

# Author: Karandeep Chahal
# Co-Author: Gemini AI

# Pet project to help me paint

import sys
import gi
import cairo
from PIL import Image, UnidentifiedImageError

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, Gio, GLib


class ColorPickerWindow(Adw.ApplicationWindow):
    LOUPE_RADIUS = 72
    ZOOM_FACTOR = 8
    SAMPLE_RADIUS = 9

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_title("Image Color Picker")
        self.set_default_size(1000, 650)

        self.pil_image = None
        self.current_hex = "#3584E4"
        self.recent_colors = []
        self.hover_pos = None
        self.last_image_rect = None
        self.zoom_enabled = True

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(root_box)

        header = Adw.HeaderBar()
        root_box.append(header)

        open_btn = Gtk.Button(label="Open Image")
        open_btn.set_icon_name("document-open-symbolic")
        open_btn.connect("clicked", self.on_open_clicked)
        header.pack_start(open_btn)

        zoom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        zoom_box.set_valign(Gtk.Align.CENTER)
        zoom_label = Gtk.Label(label="Zoom")
        self.zoom_switch = Gtk.Switch()
        self.zoom_switch.set_active(True)
        self.zoom_switch.set_tooltip_text("Toggle zoom loupe (Ctrl+Z)")
        self.zoom_switch.connect("notify::active", self.on_zoom_toggled)
        zoom_box.append(zoom_label)
        zoom_box.append(self.zoom_switch)
        header.pack_end(zoom_box)

        # Ctrl+Z shortcut to toggle zoom
        shortcut_controller = Gtk.ShortcutController.new()
        shortcut_controller.set_scope(Gtk.ShortcutScope.GLOBAL)
        zoom_shortcut = Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>z"),
            Gtk.CallbackAction.new(self.on_zoom_shortcut),
        )
        shortcut_controller.add_shortcut(zoom_shortcut)
        self.add_controller(shortcut_controller)

        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_vexpand(True)
        root_box.append(self.toast_overlay)

        content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.toast_overlay.set_child(content_box)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)

        self.picture = Gtk.Picture()
        self.picture.set_can_shrink(False)
        self.picture.set_halign(Gtk.Align.CENTER)
        self.picture.set_valign(Gtk.Align.CENTER)
        scrolled.set_child(self.picture)

        self.image_overlay = Gtk.Overlay()
        self.image_overlay.set_hexpand(True)
        self.image_overlay.set_vexpand(True)
        self.image_overlay.set_child(scrolled)

        self.loupe_area = Gtk.DrawingArea()
        self.loupe_area.set_can_target(False)
        self.loupe_area.set_hexpand(True)
        self.loupe_area.set_vexpand(True)
        self.loupe_area.set_draw_func(self.draw_loupe)
        self.image_overlay.add_overlay(self.loupe_area)

        motion_controller = Gtk.EventControllerMotion.new()
        motion_controller.connect("motion", self.on_motion)
        motion_controller.connect("leave", self.on_leave)
        self.image_overlay.add_controller(motion_controller)

        click_gesture = Gtk.GestureClick.new()
        click_gesture.connect("pressed", self.on_image_clicked)
        self.image_overlay.add_controller(click_gesture)

        content_box.append(self.image_overlay)
        content_box.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))

        side_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        side_panel.set_size_request(240, -1)
        side_panel.set_margin_top(16)
        side_panel.set_margin_bottom(16)
        side_panel.set_margin_start(16)
        side_panel.set_margin_end(16)
        content_box.append(side_panel)

        panel_title = Gtk.Label(label="Picked Color")
        panel_title.add_css_class("heading")
        panel_title.set_halign(Gtk.Align.START)
        side_panel.append(panel_title)

        self.color_block = Gtk.DrawingArea()
        self.color_block.set_content_width(200)
        self.color_block.set_content_height(120)
        self.color_block.set_draw_func(self.draw_main_block)
        side_panel.append(self.color_block)

        self.hex_label = Gtk.Label(label="Hex: #------")
        self.hex_label.add_css_class("title-2")
        self.hex_label.set_halign(Gtk.Align.START)
        side_panel.append(self.hex_label)

        self.rgb_label = Gtk.Label(label="RGB: (---, ---, ---)")
        self.rgb_label.add_css_class("dim-label")
        self.rgb_label.set_halign(Gtk.Align.START)
        side_panel.append(self.rgb_label)

        copy_btn = Gtk.Button(label="Copy Hex")
        copy_btn.set_icon_name("edit-copy-symbolic")
        copy_btn.add_css_class("suggested-action")
        copy_btn.connect("clicked", self.on_copy_clicked)
        side_panel.append(copy_btn)

        side_panel.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        recent_title = Gtk.Label(label="Recent Picks")
        recent_title.add_css_class("heading")
        recent_title.set_halign(Gtk.Align.START)
        side_panel.append(recent_title)

        self.recent_flow = Gtk.FlowBox()
        self.recent_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.recent_flow.set_max_children_per_line(4)
        self.recent_flow.set_min_children_per_line(4)
        self.recent_flow.set_column_spacing(8)
        self.recent_flow.set_row_spacing(8)
        side_panel.append(self.recent_flow)

    def on_zoom_shortcut(self, _widget, _args):
        new_state = not self.zoom_switch.get_active()
        self.zoom_switch.set_active(new_state)
        return True

    def on_zoom_toggled(self, switch, _pspec):
        self.zoom_enabled = switch.get_active()
        if not self.zoom_enabled:
            self.hover_pos = None
        self.loupe_area.queue_draw()

    def get_image_pixel_at(self, x, y):
        if not self.pil_image:
            return None

        alloc = self.picture.get_allocation()
        pic_w, pic_h = alloc.width, alloc.height
        img_w, img_h = self.pil_image.size
        if pic_w <= 0 or pic_h <= 0 or img_w <= 0 or img_h <= 0:
            return None

        translated = self.image_overlay.translate_coordinates(self.picture, x, y)
        if translated is None:
            return None
        pic_x, pic_y = translated

        scale = min(pic_w / img_w, pic_h / img_h)
        draw_w = img_w * scale
        draw_h = img_h * scale
        offset_x = (pic_w - draw_w) / 2.0
        offset_y = (pic_h - draw_h) / 2.0

        if not (offset_x <= pic_x < offset_x + draw_w and offset_y <= pic_y < offset_y + draw_h):
            return None

        px = int((pic_x - offset_x) / scale)
        py = int((pic_y - offset_y) / scale)
        px = max(0, min(px, img_w - 1))
        py = max(0, min(py, img_h - 1))
        return px, py

    def draw_loupe(self, area, cr, width, height):
        if not self.zoom_enabled or not self.pil_image or self.hover_pos is None:
            return

        x, y = self.hover_pos
        coords = self.get_image_pixel_at(x, y)
        if coords is None:
            return

        px, py = coords
        img_w, img_h = self.pil_image.size
        r = self.LOUPE_RADIUS
        sr = self.SAMPLE_RADIUS

        cx = min(max(x + 28, r + 8), width - r - 8)
        cy = min(max(y - 28, r + 8), height - r - 8)

        patch_size = sr * 2 + 1
        patch = Image.new("RGB", (patch_size, patch_size), (0, 0, 0))
        left = px - sr
        top = py - sr
        crop_left = max(0, left)
        crop_top = max(0, top)
        crop_right = min(img_w, px + sr + 1)
        crop_bottom = min(img_h, py + sr + 1)

        if crop_right > crop_left and crop_bottom > crop_top:
            cropped = self.pil_image.crop((crop_left, crop_top, crop_right, crop_bottom))
            patch.paste(cropped, (crop_left - left, crop_top - top))

        raw = patch.tobytes()
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, patch_size, patch_size)
        buf = surf.get_data()
        mv = memoryview(buf)
        for i in range(patch_size * patch_size):
            rgb_i = i * 3
            argb_i = i * 4
            mv[argb_i] = raw[rgb_i + 2]
            mv[argb_i + 1] = raw[rgb_i + 1]
            mv[argb_i + 2] = raw[rgb_i]
            mv[argb_i + 3] = 255
        surf.mark_dirty()

        cr.save()
        cr.arc(cx, cy, r, 0, 2 * 3.14159265)
        cr.clip()

        scale = self.ZOOM_FACTOR
        draw_origin_x = cx - (sr + 0.5) * scale
        draw_origin_y = cy - (sr + 0.5) * scale

        cr.translate(draw_origin_x, draw_origin_y)
        cr.scale(scale, scale)
        pattern = cairo.SurfacePattern(surf)
        pattern.set_filter(cairo.FILTER_NEAREST)
        cr.set_source(pattern)
        cr.paint()
        cr.restore()

        box_size = scale
        box_x = cx - box_size / 2.0
        box_y = cy - box_size / 2.0
        cr.save()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.95)
        cr.set_line_width(2.0)
        cr.rectangle(box_x, box_y, box_size, box_size)
        cr.stroke()
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.85)
        cr.set_line_width(1.0)
        cr.rectangle(box_x - 1, box_y - 1, box_size + 2, box_size + 2)
        cr.stroke()

        cr.arc(cx, cy, r, 0, 2 * 3.14159265)
        cr.set_source_rgba(0.15, 0.15, 0.15, 0.9)
        cr.set_line_width(3.0)
        cr.stroke()

        cr.arc(cx, cy, r - 1.5, 0, 2 * 3.14159265)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.85)
        cr.set_line_width(1.5)
        cr.stroke()
        cr.restore()

    def on_motion(self, controller, x, y):
        if not self.zoom_enabled:
            return
        self.hover_pos = (x, y)
        self.loupe_area.queue_draw()

    def on_leave(self, controller):
        self.hover_pos = None
        self.loupe_area.queue_draw()

    def draw_rounded_rect(self, cr, width, height, hex_color, radius=10):
        rgba = Gdk.RGBA()
        if not rgba.parse(hex_color):
            rgba.parse("#3584E4")

        max_radius = min(width, height) / 2.0
        radius = max(0.0, min(radius, max_radius))

        degrees = 3.14159265 / 180.0
        cr.new_sub_path()
        cr.arc(width - radius, radius, radius, -90 * degrees, 0 * degrees)
        cr.arc(width - radius, height - radius, radius, 0 * degrees, 90 * degrees)
        cr.arc(radius, height - radius, radius, 90 * degrees, 180 * degrees)
        cr.arc(radius, radius, radius, 180 * degrees, 270 * degrees)
        cr.close_path()

        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 1.0)
        cr.fill_preserve()

        cr.set_source_rgba(0.5, 0.5, 0.5, 0.4)
        cr.set_line_width(1.5)
        cr.stroke()

    def draw_main_block(self, area, cr, width, height):
        self.draw_rounded_rect(cr, width, height, self.current_hex, radius=12)

    def update_active_color(self, hex_code, r, g, b):
        self.current_hex = hex_code
        self.hex_label.set_label(f"Hex: {self.current_hex}")
        self.rgb_label.set_label(f"RGB: ({r}, {g}, {b})")
        self.color_block.queue_draw()

    def add_recent_color(self, hex_code, r, g, b):
        if hex_code in self.recent_colors:
            self.recent_colors.remove(hex_code)

        self.recent_colors.insert(0, hex_code)
        if len(self.recent_colors) > 8:
            self.recent_colors.pop()

        while child := self.recent_flow.get_first_child():
            self.recent_flow.remove(child)

        for color in self.recent_colors:
            swatch = Gtk.DrawingArea()
            swatch.set_content_width(42)
            swatch.set_content_height(32)
            swatch.set_tooltip_text(color)
            swatch.set_draw_func(
                lambda area, cr, w, h, c=color: self.draw_rounded_rect(cr, w, h, c, radius=6)
            )

            btn = Gtk.Button()
            btn.set_child(swatch)
            btn.add_css_class("flat")
            btn.set_margin_top(0)
            btn.set_margin_bottom(0)
            btn.set_margin_start(0)
            btn.set_margin_end(0)
            btn.connect("clicked", lambda b, c=color: self.on_recent_clicked(c))
            self.recent_flow.append(btn)

    def on_recent_clicked(self, hex_code):
        r = int(hex_code[1:3], 16)
        g = int(hex_code[3:5], 16)
        b = int(hex_code[5:7], 16)
        self.update_active_color(hex_code, r, g, b)

    def on_open_clicked(self, button):
        dialog = Gtk.FileDialog()
        filter_img = Gtk.FileFilter()
        filter_img.set_name("Images")
        filter_img.add_mime_type("image/png")
        filter_img.add_mime_type("image/jpeg")
        filter_img.add_mime_type("image/webp")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filter_img)
        dialog.set_filters(filters)

        dialog.open(self, None, self.on_file_selected)

    def on_file_selected(self, dialog, result):
        try:
            file = dialog.open_finish(result)
            path = file.get_path()
            if not path:
                self.toast_overlay.add_toast(Adw.Toast.new("Only local files are supported"))
                return

            with Image.open(path) as img:
                self.pil_image = img.convert("RGB")
            self.picture.set_file(file)
            self.loupe_area.queue_draw()
        except (GLib.Error, OSError, UnidentifiedImageError) as err:
            if not isinstance(err, GLib.Error) or err.code != Gtk.DialogError.DISMISSED:
                self.toast_overlay.add_toast(Adw.Toast.new("Could not open image"))

    def on_image_clicked(self, gesture, n_press, x, y):
        coords = self.get_image_pixel_at(x, y)
        if coords is None:
            return

        px, py = coords
        r, g, b = self.pil_image.getpixel((px, py))
        hex_code = f"#{r:02X}{g:02X}{b:02X}"
        self.update_active_color(hex_code, r, g, b)
        self.add_recent_color(hex_code, r, g, b)

    def on_copy_clicked(self, button):
        clipboard = Gdk.Display.get_default().get_clipboard()
        clipboard.set(self.current_hex)
        toast = Adw.Toast.new(f"Copied {self.current_hex} to clipboard")
        self.toast_overlay.add_toast(toast)


class ColorPickerApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="com.example.ImageColorPicker",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = ColorPickerWindow(application=self)
        win.present()


if __name__ == "__main__":
    app = ColorPickerApp()
    sys.exit(app.run(sys.argv))
