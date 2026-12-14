import os
import tkinter as tk
from tkinter import messagebox
import fitz
from PIL import Image, ImageTk

from config import (
    STATUS_COLORS, MARKER_FLASH_COLOR, MARKER_SELECTION_COLOR,
    MARKER_FILL_COLOR,
    MARKER_CLICK_DELAY_MS, MARKER_FLASH_MS,
    DEFAULT_THICKNESS, DEFAULT_RADIUS,
    ARROW_STEP_PX, ARROW_STEP_SHIFT_PX
)
from data_manager import DataManager


class CanvasManager:
    """Управляет холстом технологической схемы, отрисовкой и перемещением маркеров."""

    def __init__(self, app, canvas, status_label):
        self.app = app
        self.canvas = canvas
        self.status_label = status_label

        self.current_image_path = None
        self.original_image = None
        self.photo_image = None
        self.image_item = None

        self.selected_marker_index = None
        self._marker_click_job = None
        self._pending_click_marker = None
        self._marker_flash_job = None

        self._bind_events()

    def _bind_events(self):
        self.canvas.bind("<Button-1>", self.on_image_click)
        for sequence in (
            "<Left>", "<Right>", "<Up>", "<Down>",
            "<Shift-Left>", "<Shift-Right>", "<Shift-Up>", "<Shift-Down>"
        ):
            self.canvas.bind(sequence, self.on_arrow_key)
        self.canvas.bind("<Escape>", self.on_escape_key)
        self.canvas.bind("<Delete>", self.on_delete_key)

    def load_image_from_path(self, file_path):
        self.current_image_path = file_path
        if file_path.lower().endswith(".pdf"):
            document = fitz.open(file_path)
            try:
                pix = document.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            finally:
                document.close()
        else:
            with Image.open(file_path) as source:
                image = source.copy()
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGB")

        self.original_image = image
        self.display_image()
        self.status_label.configure(
            text=f"Файл: {os.path.basename(file_path)} | Размер: {image.width} × {image.height} пикс."
        )

    def display_image(self):
        if self.original_image is None:
            return
        self.photo_image = ImageTk.PhotoImage(self.original_image)
        self.canvas.delete("all")
        self.image_item = self.canvas.create_image(0, 0, anchor="nw", image=self.photo_image)
        self.canvas.configure(
            scrollregion=(0, 0, self.original_image.width, self.original_image.height)
        )
        self.draw_markers()

    def on_image_click(self, event):
        if self.original_image is None:
            return

        current_items = self.canvas.find_withtag("current")
        if current_items:
            tags = self.canvas.gettags(current_items[-1])
            if any(tag.startswith("marker_item_") for tag in tags):
                return

        x = int(self.canvas.canvasx(event.x))
        y = int(self.canvas.canvasy(event.y))

        if 0 <= x < self.original_image.width and 0 <= y < self.original_image.height:
            self.app.request_add_marker(x, y)

    def draw_markers(self):
        if self.original_image is None:
            return

        self.canvas.delete("marker")
        self.canvas.delete("marker_flash")

        if self._marker_flash_job is not None:
            try:
                self.app.after_cancel(self._marker_flash_job)
            except Exception:
                pass
            self._marker_flash_job = None

        for index, marker in enumerate(self.app.markers):
            x, y = int(marker.get("x", 0)), int(marker.get("y", 0))
            radius = int(marker.get("radius", DEFAULT_RADIUS))
            thickness = int(marker.get("thickness", DEFAULT_THICKNESS))
            status = marker.get("status", "Рабочий")
            color = marker.get("color", STATUS_COLORS.get(status, "#20B85A"))
            unique_tag = f"marker_item_{index}"

            self.canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill=MARKER_FILL_COLOR, outline=color, width=thickness,
                tags=("marker", unique_tag)
            )

            tag_text = DataManager.clean_tag_text(marker.get("tag", ""))
            if tag_text:
                font_size = max(8, min(16, int(radius * 0.7)))
                self.canvas.create_text(
                    x, y, text=tag_text, fill=color, anchor="center",
                    font=("Arial", font_size, "bold"), tags=("marker", unique_tag)
                )

            self.canvas.tag_bind(unique_tag, "<Button-1>", lambda e, i=index: self.on_marker_click(e, i))
            self.canvas.tag_bind(unique_tag, "<Double-Button-1>", lambda e, i=index: self.on_marker_double_click(e, i))
            self.canvas.tag_bind(unique_tag, "<Button-3>", lambda e, i=index: self.on_marker_right_click(e, i))

        if self.image_item is not None:
            self.canvas.tag_lower(self.image_item)

        self.draw_marker_selection()

    def draw_marker_selection(self):
        self.canvas.delete("marker_selection")
        if self.selected_marker_index is None or not (0 <= self.selected_marker_index < len(self.app.markers)):
            self.selected_marker_index = None
            return

        marker = self.app.markers[self.selected_marker_index]
        x, y = int(marker.get("x", 0)), int(marker.get("y", 0))
        radius = int(marker.get("radius", DEFAULT_RADIUS)) + 5

        self.canvas.create_oval(
            x - radius, y - radius, x + radius, y + radius,
            fill="", outline=MARKER_SELECTION_COLOR, width=1, dash=(4, 3),
            tags=("marker_selection",)
        )

    def select_marker(self, marker_index, focus_canvas=True):
        if marker_index is None or not (0 <= marker_index < len(self.app.markers)):
            return
        self.selected_marker_index = marker_index
        self.draw_marker_selection()
        if focus_canvas:
            self.canvas.focus_set()

    def deselect_marker(self):
        self.selected_marker_index = None
        self.draw_marker_selection()

    def scroll_to_marker(self, marker):
        try:
            iw, ih = self.original_image.width, self.original_image.height
            x, y = float(marker.get("x", 0)), float(marker.get("y", 0))
            vw, vh = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())

            fx = (x - vw / 2.0) / iw if iw > vw else 0.0
            fy = (y - vh / 2.0) / ih if ih > vh else 0.0

            self.canvas.xview_moveto(min(max(fx, 0.0), 1.0))
            self.canvas.yview_moveto(min(max(fy, 0.0), 1.0))
        except Exception:
            pass

    def flash_marker(self, marker):
        try:
            if self._marker_flash_job is not None:
                self.app.after_cancel(self._marker_flash_job)
                self._marker_flash_job = None

            self.canvas.delete("marker_flash")
            x, y = int(marker.get("x", 0)), int(marker.get("y", 0))
            radius = int(marker.get("radius", DEFAULT_RADIUS)) + 6

            self.canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill="", outline=MARKER_FLASH_COLOR, width=3, dash=(5, 3),
                tags=("marker_flash",)
            )
            self._marker_flash_job = self.app.after(MARKER_FLASH_MS, self.remove_marker_flash)
        except Exception:
            pass

    def remove_marker_flash(self):
        self._marker_flash_job = None
        try:
            self.canvas.delete("marker_flash")
        except Exception:
            pass

    def on_escape_key(self, event=None):
        if self.selected_marker_index is not None:
            self.deselect_marker()
            self.status_label.configure(text="Выбор маркера снят")
        return "break"

    def on_delete_key(self, event=None):
        if self.selected_marker_index is not None:
            self.app.delete_selected_marker()
        return "break"

    def on_arrow_key(self, event):
        if self.original_image is None or self.selected_marker_index is None:
            return "break"
        if not (0 <= self.selected_marker_index < len(self.app.markers)):
            self.deselect_marker()
            return "break"

        steps = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
        dx, dy = steps.get(event.keysym, (0, 0))
        if dx == 0 and dy == 0:
            return "break"

        step = ARROW_STEP_SHIFT_PX if event.state & 0x0001 else ARROW_STEP_PX
        self.move_selected_marker(dx * step, dy * step)
        return "break"

    def move_selected_marker(self, dx, dy):
        marker = self.app.markers[self.selected_marker_index]
        x = min(max(int(marker.get("x", 0)) + dx, 0), self.original_image.width - 1)
        y = min(max(int(marker.get("y", 0)) + dy, 0), self.original_image.height - 1)

        if x == int(marker.get("x", 0)) and y == int(marker.get("y", 0)):
            return

        marker["x"], marker["y"] = x, y
        self.draw_markers()
        self.app.refresh_used_table_if_active()

        display_name = self.app.marker_display_name(marker) or "маркера"
        self.status_label.configure(text=f"Маркер {display_name} перемещён: X = {x}, Y = {y}.")

    def on_marker_click(self, event, marker_index):
        if self._marker_click_job is not None:
            self.app.after_cancel(self._marker_click_job)
            self._marker_click_job = None
        self._pending_click_marker = marker_index
        self._marker_click_job = self.app.after(MARKER_CLICK_DELAY_MS, self.fire_pending_marker_click)
        return "break"

    def fire_pending_marker_click(self):
        self._marker_click_job = None
        marker_index = self._pending_click_marker
        self._pending_click_marker = None
        if marker_index is not None:
            self.select_marker(marker_index)
            self.app.show_marker_in_used_table(marker_index)

    def on_marker_double_click(self, event, marker_index):
        if self._marker_click_job is not None:
            self.app.after_cancel(self._marker_click_job)
            self._marker_click_job = None
        self._pending_click_marker = None
        self.select_marker(marker_index, focus_canvas=False)
        self.app.open_instrument_card(marker_index)
        return "break"

    def on_marker_right_click(self, event, marker_index):
        self.select_marker(marker_index, focus_canvas=False)
        self.app.open_instrument_card(marker_index)
        return "break"

    def cancel_pending_click(self):
        if self._marker_click_job is not None:
            try:
                self.app.after_cancel(self._marker_click_job)
            except Exception:
                pass
            self._marker_click_job = None
        self._pending_click_marker = None

            
    