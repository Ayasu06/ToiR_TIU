from tkinter import messagebox
import customtkinter as ctk

from config import STATUS_COLORS, STATUS_OPTIONS, DEFAULT_THICKNESS, DEFAULT_RADIUS


class InstrumentCardWindow(ctk.CTkToplevel):
    """Окно просмотра характеристик прибора и настройки внешнего вида его маркера."""

    def __init__(self, app, marker_index):
        super().__init__(app)
        self.app = app
        self.marker_index = marker_index
        self.marker = self.app.markers[marker_index]

        self.title(f"Карточка прибора — {self.app.marker_display_name(self.marker) or 'Прибор'}")
        self.geometry("680x780")
        self.minsize(480, 550)
        self.transient(app)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkFrame(self)
        header.grid(row=0, column=0, padx=15, pady=15, sticky="ew")

        ctk.CTkLabel(
            header,
            text=self.app.marker_display_name(self.marker) or "Прибор",
            font=("Arial", 24, "bold")
        ).pack(anchor="w", padx=15, pady=(12, 3))

        ctk.CTkLabel(
            header,
            text=self.marker.get("name", ""),
            font=("Arial", 14),
            wraplength=550,
            justify="left"
        ).pack(anchor="w", padx=15, pady=(0, 12))

        appearance_frame = ctk.CTkFrame(self)
        appearance_frame.grid(row=1, column=0, padx=15, pady=5, sticky="ew")
        appearance_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            appearance_frame, text="Оформление маркера", font=("Arial", 15, "bold")
        ).grid(row=0, column=0, columnspan=3, padx=10, pady=8, sticky="w")

        ctk.CTkLabel(appearance_frame, text="Статус прибора:").grid(
            row=1, column=0, padx=10, pady=6, sticky="w"
        )
        self.status_menu = ctk.CTkOptionMenu(appearance_frame, values=STATUS_OPTIONS, width=200)
        current_status = self.marker.get("status", "Рабочий")
        self.status_menu.set(current_status if current_status in STATUS_OPTIONS else "Рабочий")
        self.status_menu.grid(row=1, column=1, padx=10, pady=6, sticky="w")

        ctk.CTkLabel(appearance_frame, text="Толщина рамки:").grid(
            row=2, column=0, padx=10, pady=6, sticky="w"
        )
        self.thickness_slider = ctk.CTkSlider(appearance_frame, from_=1, to=8, number_of_steps=7)
        self.thickness_slider.set(self.marker.get("thickness", DEFAULT_THICKNESS))
        self.thickness_slider.grid(row=2, column=1, padx=10, pady=6, sticky="ew")

        thickness_label = ctk.CTkLabel(
            appearance_frame, text=f"{self.marker.get('thickness', DEFAULT_THICKNESS)} px", width=45
        )
        thickness_label.grid(row=2, column=2, padx=5, pady=6)
        self.thickness_slider.configure(
            command=lambda v: thickness_label.configure(text=f"{int(round(v))} px")
        )

        ctk.CTkLabel(appearance_frame, text="Размер окружности:").grid(
            row=3, column=0, padx=10, pady=6, sticky="w"
        )
        self.radius_slider = ctk.CTkSlider(appearance_frame, from_=6, to=35, number_of_steps=29)
        self.radius_slider.set(self.marker.get("radius", DEFAULT_RADIUS))
        self.radius_slider.grid(row=3, column=1, padx=10, pady=6, sticky="ew")

        radius_label = ctk.CTkLabel(
            appearance_frame, text=f"{self.marker.get('radius', DEFAULT_RADIUS)} px", width=45
        )
        radius_label.grid(row=3, column=2, padx=5, pady=6)
        self.radius_slider.configure(
            command=lambda v: radius_label.configure(text=f"{int(round(v))} px")
        )

        details_frame = ctk.CTkScrollableFrame(self, label_text="Характеристики прибора")
        details_frame.grid(row=2, column=0, padx=15, pady=5, sticky="nsew")
        details_frame.grid_columnconfigure(1, weight=1)

        instrument_data = self.marker.get("data", {})
        for idx, (fname, fval) in enumerate(instrument_data.items()):
            ctk.CTkLabel(
                details_frame, text=f"{fname}:", font=("Arial", 12, "bold"),
                anchor="nw", justify="left", wraplength=180
            ).grid(row=idx * 2, column=0, padx=10, pady=8, sticky="nw")

            ctk.CTkLabel(
                details_frame, text=str(fval) if fval else "—", font=("Arial", 12),
                anchor="nw", justify="left", wraplength=350
            ).grid(row=idx * 2, column=1, padx=10, pady=8, sticky="new")

            ctk.CTkFrame(details_frame, height=1, fg_color=("gray80", "gray30")).grid(
                row=idx * 2 + 1, column=0, columnspan=2, sticky="ew", padx=10
            )

        coords_frame = ctk.CTkFrame(self)
        coords_frame.grid(row=3, column=0, padx=15, pady=8, sticky="ew")
        ctk.CTkLabel(
            coords_frame,
            text=f"Координаты на схеме: X = {self.marker['x']}, Y = {self.marker['y']}",
            font=("Arial", 12)
        ).pack(padx=10, pady=8)

        buttons_frame = ctk.CTkFrame(self, fg_color="transparent")
        buttons_frame.grid(row=4, column=0, padx=15, pady=(5, 15), sticky="ew")
        buttons_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            buttons_frame, text="Применить оформление", command=self._save_appearance
        ).grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            buttons_frame, text="Найти в таблице",
            command=lambda: self.app.show_marker_in_used_table(self.marker_index)
        ).grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            buttons_frame, text="Закрыть", command=self.destroy
        ).grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

    def _save_appearance(self):
        new_status = self.status_menu.get()
        self.marker["status"] = new_status
        self.marker["color"] = STATUS_COLORS[new_status]
        self.marker["thickness"] = int(round(self.thickness_slider.get()))
        self.marker["radius"] = int(round(self.radius_slider.get()))

        self.app.canvas_manager.draw_markers()
        self.app.refresh_used_table_if_active()
        self.app.status_label.configure(
            text="Настройки маркера обновлены. Не забудьте сохранить координаты."
        )
        messagebox.showinfo("Настройки сохранены", "Оформление маркера обновлено.")