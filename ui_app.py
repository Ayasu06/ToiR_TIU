import os
import json
import uuid
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
import pandas as pd
from tksheet import Sheet

from config import (
    USED_TABLE_NAME, STATUS_COLORS, STATUS_OPTIONS,
    USED_ROW_HIGHLIGHT_BG, USED_ROW_HIGHLIGHT_FG,
    DEFAULT_THICKNESS, DEFAULT_RADIUS,
    TREE_WINDOW_TITLE, TREE_WINDOW_SIZE, TREE_WINDOW_MIN_SIZE,
    TREE_ROW_HEIGHT
)
from data_manager import DataManager
from canvas_manager import CanvasManager
from instrument_card import InstrumentCardWindow

STATUS_TREE_TAGS = {
    status: f"marker_status_{index}" for index, status in enumerate(STATUS_COLORS)
}


class App(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("База приборов и технологические схемы")
        self.geometry("1450x900")
        self.minsize(1000, 650)

        self.data_manager = DataManager()

        self.df = pd.DataFrame()
        self.grouped_data = {}
        self.current_table_name = None
        self.selected_instrument = None

        self.markers = []
        self.used_table_uids = []
        self.instrument_tree_window = None

        self.default_status = "Рабочий"
        self.default_thickness = DEFAULT_THICKNESS
        self.default_radius = DEFAULT_RADIUS

        self.create_interface()
        self.update_table_selector_values()
    def create_interface(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self.top_bar = ctk.CTkFrame(self, height=42)
        self.top_bar.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 0), sticky="ew")
        self.top_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.top_bar,
            text="Панель инструментов:",
            font=("Arial", 13, "bold")
        ).grid(row=0, column=0, padx=(12, 10), pady=8, sticky="w")

        self.marker_panel_var = ctk.BooleanVar(value=False)
        self.marker_panel_switch = ctk.CTkSwitch(
            self.top_bar,
            text="Показать настройки маркеров",
            variable=self.marker_panel_var,
            command=self.toggle_marker_settings_panel,
            font=("Arial", 13)
        )
        self.marker_panel_switch.grid(row=0, column=1, padx=10, pady=8, sticky="w")

        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        self.left_frame.grid_columnconfigure(0, weight=1)
        self.left_frame.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            self.left_frame,
            text="База данных приборов",
            font=("Arial", 20, "bold")
        ).grid(row=0, column=0, padx=10, pady=10)

        db_buttons = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        db_buttons.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        db_buttons.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            db_buttons,
            text="Загрузить Excel",
            command=self.load_excel
        ).grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            db_buttons,
            text="Загрузить SQLite / SQL",
            command=self.load_sql
        ).grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            db_buttons,
            text="Дерево приборов",
            command=self.open_instrument_tree,
            height=30
        ).grid(row=1, column=0, columnspan=2, padx=5, pady=(2, 5), sticky="ew")

        self.table_selector = ctk.CTkComboBox(
            self.left_frame,
            values=[],
            command=self.on_table_change
        )
        self.table_selector.grid(row=2, column=0, padx=10, pady=(5, 2), sticky="ew")

        self.group_selector = ctk.CTkComboBox(
            self.left_frame,
            values=["Сначала загрузите таблицу"],
            command=self.on_group_change,
            state="disabled"
        )
        self.group_selector.grid(row=3, column=0, padx=10, pady=(2, 5), sticky="ew")

        self.sheet = Sheet(self.left_frame, data=[], headers=[])
        self.sheet.enable_bindings((
            "single_select", "row_select", "column_select", "arrowkeys",
            "right_click_popup_menu", "copy", "select_all",
            "column_width_resize", "row_height_resize"
        ))
        self.sheet.grid(row=4, column=0, padx=10, pady=10, sticky="nsew")
        self.sheet.extra_bindings([("cell_select", self.on_cell_select)])
        self.sheet.bind("<ButtonRelease-1>", self.on_sheet_mouse_click, add="+")

        self.selection_frame = ctk.CTkFrame(self.left_frame)
        self.selection_frame.grid(row=5, column=0, padx=10, pady=10, sticky="ew")
        self.selection_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.selection_frame,
            text="Выбранный прибор:",
            font=("Arial", 14, "bold")
        ).grid(row=0, column=0, padx=10, pady=(8, 2), sticky="w")

        self.selected_instrument_label = ctk.CTkLabel(
            self.selection_frame,
            text="Прибор не выбран",
            wraplength=350,
            justify="left"
        )
        self.selected_instrument_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")

        ctk.CTkButton(
            self.selection_frame,
            text="Снять выбор",
            command=self.clear_instrument_selection,
            height=30
        ).grid(row=2, column=0, padx=10, pady=(5, 10), sticky="ew")

        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=1, column=1, padx=10, pady=10, sticky="nsew")
        self.right_frame.grid_columnconfigure(0, weight=1)
        self.right_frame.grid_rowconfigure(1, weight=1)

        image_header = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        image_header.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        image_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            image_header,
            text="Технологическая схема",
            font=("Arial", 20, "bold")
        ).grid(row=0, column=0, padx=5, pady=5, sticky="w")

        ctk.CTkButton(
            image_header,
            text="Загрузить изображение",
            command=self.load_image,
            width=190
        ).grid(row=0, column=1, padx=5, pady=5)

        self.image_frame = ctk.CTkFrame(self.right_frame)
        self.image_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        self.image_frame.grid_columnconfigure(0, weight=1)
        self.image_frame.grid_rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            self.image_frame,
            background="#E8E8E8",
            highlightthickness=0
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")

        h_scroll = tk.Scrollbar(
            self.image_frame,
            orient="horizontal",
            command=self.canvas.xview
        )
        h_scroll.grid(row=1, column=0, sticky="ew")

        v_scroll = tk.Scrollbar(
            self.image_frame,
            orient="vertical",
            command=self.canvas.yview
        )
        v_scroll.grid(row=0, column=1, sticky="ns")

        self.canvas.configure(
            xscrollcommand=h_scroll.set,
            yscrollcommand=v_scroll.set
        )

        self.status_label = ctk.CTkLabel(
            self.right_frame,
            text="Схема не загружена",
            anchor="w"
        )
        self.status_label.grid(row=2, column=0, padx=10, pady=5, sticky="ew")

        self.canvas_manager = CanvasManager(self, self.canvas, self.status_label)

        self._build_marker_settings_panel()
        self.toggle_marker_settings_panel()

    def _build_marker_settings_panel(self):
        self.marker_frame = ctk.CTkFrame(self.right_frame)
        self.marker_frame.grid(row=3, column=0, padx=10, pady=10, sticky="ew")
        self.marker_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.marker_frame,
            text="Настройки маркеров",
            font=("Arial", 14, "bold")
        ).grid(row=0, column=0, padx=10, pady=(8, 4), sticky="w")

        ctk.CTkLabel(
            self.marker_frame,
            text=(
                "Выберите прибор в таблице и нажмите на схему. "
                "Щелчок по рамке открывает строку в «Используемых приборах», "
                "двойной щелчок или ПКМ — карточку. "
                "Выбранный маркер двигается стрелками (1 px / Shift+стрелка — 10 px), "
                "Esc — снять выбор, Delete — удалить."
            ),
            wraplength=650,
            justify="left"
        ).grid(row=1, column=0, padx=10, pady=5, sticky="w")

        settings_frame = ctk.CTkFrame(self.marker_frame, fg_color="transparent")
        settings_frame.grid(row=2, column=0, padx=5, pady=5, sticky="ew")
        settings_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(settings_frame, text="Статус нового прибора:").grid(
            row=0, column=0, padx=5, pady=5, sticky="w"
        )
        self.status_selector = ctk.CTkOptionMenu(
            settings_frame,
            values=STATUS_OPTIONS,
            command=lambda v: setattr(self, "default_status", v),
            width=180
        )
        self.status_selector.set(self.default_status)
        self.status_selector.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ctk.CTkLabel(settings_frame, text="Толщина рамки:").grid(
            row=1, column=0, padx=5, pady=5, sticky="w"
        )
        self.thickness_slider = ctk.CTkSlider(
            settings_frame,
            from_=1,
            to=8,
            number_of_steps=7,
            command=self._on_thickness_change
        )
        self.thickness_slider.set(self.default_thickness)
        self.thickness_slider.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        self.thickness_value_label = ctk.CTkLabel(
            settings_frame,
            text=f"{self.default_thickness} px",
            width=45
        )
        self.thickness_value_label.grid(row=1, column=2, padx=5, pady=5)

        ctk.CTkLabel(settings_frame, text="Размер окружности:").grid(
            row=2, column=0, padx=5, pady=5, sticky="w"
        )
        self.radius_slider = ctk.CTkSlider(
            settings_frame,
            from_=6,
            to=35,
            number_of_steps=29,
            command=self._on_radius_change
        )
        self.radius_slider.set(self.default_radius)
        self.radius_slider.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        self.radius_value_label = ctk.CTkLabel(
            settings_frame,
            text=f"{self.default_radius} px",
            width=45
        )
        self.radius_value_label.grid(row=2, column=2, padx=5, pady=5)

        palette_frame = ctk.CTkFrame(self.marker_frame, fg_color="transparent")
        palette_frame.grid(row=3, column=0, padx=5, pady=5, sticky="ew")

        for idx, (status, color) in enumerate(STATUS_COLORS.items()):
            item = ctk.CTkFrame(palette_frame, fg_color="transparent")
            item.grid(row=0, column=idx, padx=5, pady=3)
            tk.Label(item, text="  ", bg=color, relief="solid", bd=1).pack(
                side="left", padx=(0, 4)
            )
            ctk.CTkLabel(item, text=status, font=("Arial", 10)).pack(side="left")

        marker_buttons = ctk.CTkFrame(self.marker_frame, fg_color="transparent")
        marker_buttons.grid(row=4, column=0, padx=5, pady=5, sticky="ew")
        marker_buttons.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            marker_buttons,
            text="Сохранить координаты",
            command=self.save_markers
        ).grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            marker_buttons,
            text="Удалить со схемы",
            command=self.delete_selected_marker
        ).grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(
            marker_buttons,
            text="Удалить все маркеры",
            command=self.clear_markers
        ).grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
        
    def toggle_marker_settings_panel(self):
        if self.marker_panel_var.get():
            self.marker_frame.grid(row=3, column=0, padx=10, pady=10, sticky="ew")
        else:
            self.marker_frame.grid_remove()


    def _on_thickness_change(self, value):
        self.default_thickness = int(round(value))
        self.thickness_value_label.configure(text=f"{self.default_thickness} px")

    def _on_radius_change(self, value):
        self.default_radius = int(round(value))
        self.radius_value_label.configure(text=f"{self.default_radius} px")
    def update_table_selector_values(self):
        values = list(self.data_manager.base_tables)
        if USED_TABLE_NAME not in values:
            values.append(USED_TABLE_NAME)
        self.table_selector.configure(values=values)

    def apply_grouped_table(self, raw_df):
        self.grouped_data = self.data_manager.group_dataframe_by_first_column(raw_df)
        group_names = list(self.grouped_data.keys())

        if group_names:
            self.group_selector.configure(values=group_names, state="normal")
            first_group = group_names[0]
            self.group_selector.set(first_group)
            self.df = self.grouped_data[first_group]
        else:
            self.group_selector.configure(values=["Нет групп"], state="disabled")
            self.group_selector.set("Нет групп")
            self.df = pd.DataFrame()

        self.display_data_in_table()
        self.refresh_instrument_tree_if_open()

    def on_group_change(self, selected_group):
        if not selected_group or selected_group not in self.grouped_data:
            return
        self.clear_instrument_selection()
        self.df = self.grouped_data[selected_group]
        self.display_data_in_table()
        self.refresh_instrument_tree_if_open()

    def open_instrument_tree(self):
        """Открывает отдельное окно с деревом данных текущей таблицы."""
        window = self.instrument_tree_window
        if window is not None:
            try:
                if window.winfo_exists():
                    window.refresh_tree()
                    window.lift()
                    window.focus_set()
                    return
            except Exception:
                pass
        self.instrument_tree_window = InstrumentTreeWindow(self)

    def refresh_instrument_tree_if_open(self):
        """Обновляет дерево приборов, если его окно открыто."""
        window = self.instrument_tree_window
        if window is None:
            return
        try:
            if window.winfo_exists():
                window.refresh_tree()
        except Exception:
            pass

    def load_excel(self):
        file_path = filedialog.askopenfilename(
            title="Выберите Excel-файл",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")]
        )
        if not file_path:
            return

        try:
            sheets = self.data_manager.load_excel_file(file_path)
            self.update_table_selector_values()
            self.table_selector.set(sheets[0])
            self.current_table_name = sheets[0]
            self.clear_instrument_selection()
            self.apply_grouped_table(self.data_manager.get_raw_table(sheets[0]))
        except Exception as e:
            messagebox.showerror("Ошибка загрузки Excel", str(e))
    def load_sql(self):
        file_path = filedialog.askopenfilename(
            title="Выберите базу данных или SQL-файл",
            filetypes=[
                ("SQL и базы данных", "*.sql;*.db;*.sqlite;*.sqlite3"),
                ("SQL скрипты", "*.sql"),
                ("SQLite базы данных", "*.db;*.sqlite;*.sqlite3"),
                ("Все файлы", "*.*")
            ]
        )
        if not file_path:
            return

        try:
            tables = self.data_manager.load_sql_file(file_path)
            self.update_table_selector_values()
            self.table_selector.set(tables[0])
            self.current_table_name = tables[0]
            self.clear_instrument_selection()
            self.apply_grouped_table(self.data_manager.get_raw_table(tables[0]))
        except Exception as e:
            messagebox.showerror("Ошибка загрузки SQL / SQLite", str(e))

    def on_table_change(self, selected_table):
        if not selected_table:
            return

        try:
            self.current_table_name = selected_table
            self.clear_instrument_selection()

            if selected_table == USED_TABLE_NAME:
                self.group_selector.configure(
                    values=["Все используемые"],
                    state="disabled"
                )
                self.group_selector.set("Все используемые")
                self.df = self.build_used_instruments_df()
                self.display_data_in_table()
                self.refresh_instrument_tree_if_open()
                return

            raw_df = self.data_manager.get_raw_table(selected_table)
            self.apply_grouped_table(raw_df)
        except Exception as e:
            messagebox.showerror("Ошибка переключения таблицы", str(e))

    def display_data_in_table(self):
        if self.df is None:
            return
        headers = [str(col) for col in self.df.columns]
        data = self.df.fillna("").astype(str).values.tolist()
        self.sheet.set_sheet_data(data)
        self.sheet.set_header_data(headers)
        self.sheet.refresh()
    def on_cell_select(self, event=None):
        self.after_idle(self.update_selected_instrument)

    def on_sheet_mouse_click(self, event=None):
        self.after_idle(self.handle_sheet_selection)

    def handle_sheet_selection(self):
        if self.current_table_name == USED_TABLE_NAME:
            self.focus_marker_from_used_row()
        else:
            self.update_selected_instrument()

    def get_selected_row_index(self):
        try:
            current = self.sheet.get_currently_selected()
            if current is None:
                return None
            if isinstance(current, dict):
                return int(current.get("row", -1))
            return int(current[0])
        except Exception:
            return None

    def find_column(self, possible_names, df=None):
        if df is None:
            df = self.df
        if df is None or df.empty:
            return None
        normalized = [str(n).strip().lower() for n in possible_names]
        for col in df.columns:
            if str(col).strip().lower() in normalized:
                return col
        return None

    def update_selected_instrument(self):
        if self.current_table_name == USED_TABLE_NAME or self.df is None or self.df.empty:
            return

        row_index = self.get_selected_row_index()
        instrument = self.build_instrument_from_row(self.df, row_index)
        if instrument is None:
            return

        self.selected_instrument = instrument

        self.selected_instrument_label.configure(
            text=(
                f"Обозначение: {instrument['tag'] or '—'}\n"
                f"Название: {instrument['name'] or '—'}\n"
                f"ID / Серийный №: {instrument['instrument_id'] or 'не задан'}"
            )
        )

    def build_instrument_from_row(self, df, row_index):
        """Собирает словарь прибора из строки DataFrame.

        Общая функция для основной таблицы и окна «Дерево приборов»."""
        if df is None or df.empty:
            return None
        if row_index is None or not (0 <= row_index < len(df)):
            return None

        row = df.iloc[row_index]
        instrument_data = {
            str(col): DataManager.format_value(val)
            for col, val in row.items()
        }

        id_col = self.find_column(
            ["id", "id прибора", "ид", "идентификатор", "серийный номер"], df
        )
        instrument_id = DataManager.format_value(row[id_col]) if id_col else None

        tag_col = self.find_column(
            ["обозначение", "tag", "тег", "позиционное обозначение (тег)"], df
        )
        if tag_col:
            tag = DataManager.format_value(row[tag_col])
        else:
            tag = DataManager.format_value(row.iloc[0])

        name_col = self.find_column([
            "название", "наименование", "наименование оборудования",
            "наименование прибора", "назначение", "модель"
        ], df)
        if name_col:
            name = DataManager.format_value(row[name_col])
        else:
            name = DataManager.format_value(row.iloc[1]) if len(row) > 1 else ""

        return {
            "instrument_id": instrument_id,
            "id_column": str(id_col) if id_col else None,
            "tag": tag,
            "name": name,
            "row_index": row_index,
            "source_type": self.data_manager.current_database_type,
            "source_table": self.current_table_name,
            "source_path": self.data_manager.current_source_path,
            "data": instrument_data
        }

    def clear_instrument_selection(self):
        self.selected_instrument = None
        self.selected_instrument_label.configure(text="Прибор не выбран")

    def select_instrument_from_tree(self, group_name, row_index):
        """Выбор прибора в окне «Дерево приборов».

        Открывает группу прибора в основной таблице и назначает прибор
        выбранным — после этого клик по схеме ставит маркер."""
        if group_name not in self.grouped_data:
            return None

        self.clear_instrument_selection()
        self.group_selector.set(group_name)
        self.df = self.grouped_data[group_name]
        self.display_data_in_table()

        instrument = self.build_instrument_from_row(self.df, row_index)
        if instrument is None:
            return None

        self.selected_instrument = instrument
        self.selected_instrument_label.configure(
            text=(
                f"Обозначение: {instrument['tag'] or '—'}\n"
                f"Название: {instrument['name'] or '—'}\n"
                f"ID / Серийный №: {instrument['instrument_id'] or 'не задан'}"
            )
        )

        try:
            self.sheet.dehighlight_rows("all")
            self.sheet.highlight_rows(
                row_index,
                bg=USED_ROW_HIGHLIGHT_BG,
                fg=USED_ROW_HIGHLIGHT_FG
            )
            self.sheet.select_row(row_index)
            self.sheet.redraw()
            self.sheet.see(row=row_index, column=0, check_cell_visibility=False)
        except Exception:
            pass

        tag_txt = DataManager.clean_tag_text(instrument["tag"])
        label_prefix = f"Прибор {tag_txt}" if tag_txt else "Прибор"
        self.status_label.configure(
            text=f"{label_prefix} выбран в дереве — кликните по схеме, чтобы поставить маркер."
        )
        return instrument

    def marker_index_for_instrument(self, instrument):
        """Возвращает индекс маркера, привязанного к этому прибору, или None.

        Прибор совпадает, если совпадает источник данных и идентификатор
        (или, при отсутствии ID, — полный набор характеристик)."""
        if instrument is None:
            return None

        for idx, existing in enumerate(self.markers):
            same_src = (
                existing.get("source_type") == instrument.get("source_type")
                and existing.get("source_table") == instrument.get("source_table")
                and existing.get("source_path") == instrument.get("source_path")
            )
            if instrument.get("instrument_id") is not None:
                same_inst = str(existing.get("instrument_id")) == str(instrument.get("instrument_id"))
            else:
                same_inst = existing.get("data") == instrument.get("data")

            if same_src and same_inst:
                return idx
        return None

    def request_add_marker(self, x, y):
        if self.current_table_name == USED_TABLE_NAME:
            messagebox.showinfo(
                "Режим просмотра",
                "Для добавления прибора выберите исходную таблицу БД."
            )
            return

        if self.selected_instrument is None:
            messagebox.showwarning(
                "Прибор не выбран",
                "Сначала выберите строку прибора в таблице."
            )
            return

        inst = self.selected_instrument
        status = self.default_status
        marker = {
            "marker_uid": uuid.uuid4().hex,
            "instrument_id": inst["instrument_id"],
            "id_column": inst["id_column"],
            "tag": DataManager.clean_tag_text(inst["tag"]),
            "name": inst["name"],
            "row_index": inst["row_index"],
            "source_type": inst["source_type"],
            "source_table": inst["source_table"],
            "source_path": inst["source_path"],
            "data": inst["data"],
            "x": x,
            "y": y,
            "status": status,
            "color": STATUS_COLORS[status],
            "thickness": self.default_thickness,
            "radius": self.default_radius
        }

        existing_index = self.marker_index_for_instrument(marker)

        if existing_index is not None:
            dname = self.marker_display_name(marker)
            if dname:
                msg = f"Прибор {dname} уже есть на схеме.\nПереместить его?"
            else:
                msg = "Прибор уже есть на схеме.\nПереместить его?"

            if not messagebox.askyesno("Прибор уже размещён", msg):
                return

            old = self.markers[existing_index]
            for k in ("status", "color", "thickness", "radius"):
                marker[k] = old.get(k, marker[k])
            self.markers[existing_index] = marker
        else:
            self.markers.append(marker)

        m_idx = existing_index if existing_index is not None else len(self.markers) - 1
        self.canvas_manager.draw_markers()
        self.update_table_selector_values()
        self.refresh_used_table_if_active()
        self.canvas_manager.select_marker(m_idx)
        self.refresh_instrument_tree_if_open()

        t_txt = DataManager.clean_tag_text(marker.get("tag", ""))
        label_prefix = f"Привязан прибор {t_txt}" if t_txt else "Маркер добавлен"
        self.status_label.configure(text=f"{label_prefix} | X = {x}, Y = {y}")
    def marker_display_name(self, marker):
        tag = DataManager.clean_tag_text(marker.get("tag", ""))
        if tag:
            return tag
        return str(marker.get("name", "") or "").strip()

    def build_used_instruments_df(self):
        cols = [
            "Обозначение", "Наименование", "ID прибора", "Статус",
            "Цвет рамки", "Толщина рамки", "Радиус", "X", "Y",
            "Таблица-источник"
        ]
        self.used_table_uids = []
        if not self.markers:
            return pd.DataFrame(columns=cols)

        rows = []
        for m in self.markers:
            self.used_table_uids.append(m.get("marker_uid"))
            inst_id = m.get("instrument_id")
            row_dict = {
                "Обозначение": DataManager.clean_tag_text(m.get("tag", "")),
                "Наименование": m.get("name", ""),
                "ID прибора": "" if inst_id is None else str(inst_id),
                "Статус": m.get("status", "Рабочий"),
                "Цвет рамки": m.get("color", STATUS_COLORS["Рабочий"]),
                "Толщина рамки": m.get("thickness", DEFAULT_THICKNESS),
                "Радиус": m.get("radius", DEFAULT_RADIUS),
                "X": m.get("x", ""),
                "Y": m.get("y", ""),
                "Таблица-источник": m.get("source_table", "")
            }
            for k, v in m.get("data", {}).items():
                if k not in row_dict:
                    row_dict[k] = v
            rows.append(row_dict)
        return pd.DataFrame(rows)

    def refresh_used_table_if_active(self):
        if self.current_table_name == USED_TABLE_NAME:
            self.df = self.build_used_instruments_df()
            self.display_data_in_table()

    def show_marker_in_used_table(self, marker_index):
        if not (0 <= marker_index < len(self.markers)):
            return

        marker = self.markers[marker_index]
        self.update_table_selector_values()
        self.current_table_name = USED_TABLE_NAME
        self.table_selector.set(USED_TABLE_NAME)
        self.group_selector.configure(values=["Все используемые"], state="disabled")
        self.group_selector.set("Все используемые")

        self.df = self.build_used_instruments_df()
        self.display_data_in_table()

        uid = marker.get("marker_uid")
        row_idx = self.used_table_uids.index(uid) if uid in self.used_table_uids else marker_index

        try:
            self.sheet.dehighlight_rows("all")
            self.sheet.highlight_rows(
                row_idx,
                bg=USED_ROW_HIGHLIGHT_BG,
                fg=USED_ROW_HIGHLIGHT_FG
            )
            self.sheet.select_row(row_idx)
            self.sheet.redraw()
            self.sheet.see(row=row_idx, column=0, check_cell_visibility=False)
        except Exception:
            pass

        self.refresh_instrument_tree_if_open()

    def focus_marker_from_used_row(self):
        if self.canvas_manager.original_image is None or not self.markers:
            return

        row_idx = self.get_selected_row_index()
        if row_idx is None or not (0 <= row_idx < len(self.markers)):
            return

        marker = self.markers[row_idx]
        self.canvas_manager.scroll_to_marker(marker)
        self.canvas_manager.flash_marker(marker)
        self.canvas_manager.select_marker(row_idx, focus_canvas=False)

    def open_instrument_card(self, marker_index):
        if 0 <= marker_index < len(self.markers):
            InstrumentCardWindow(self, marker_index)

    def load_image(self):
        file_path = filedialog.askopenfilename(
            title="Выберите изображение или PDF",
            filetypes=[
                ("Images and PDF", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.pdf"),
                ("All files", "*.*")
            ]
        )
        if not file_path:
            return

        try:
            self.canvas_manager.load_image_from_path(file_path)
            self.load_markers()
        except Exception as e:
            messagebox.showerror("Ошибка загрузки изображения", str(e))

    def delete_selected_marker(self):
        idx = self.canvas_manager.selected_marker_index
        if idx is None or not (0 <= idx < len(self.markers)):
            messagebox.showinfo(
                "Маркер не выбран",
                "Сначала выберите маркер на схеме или в таблице."
            )
            return

        marker = self.markers[idx]
        dname = self.marker_display_name(marker)
        if dname:
            msg = f"Удалить прибор {dname} со схемы?"
        else:
            msg = "Удалить выбранный маркер со схемы?"

        if not messagebox.askyesno("Удаление маркера", msg):
            return

        self.markers.pop(idx)
        self.canvas_manager.deselect_marker()
        self.canvas_manager.cancel_pending_click()
        self.canvas_manager.draw_markers()
        self.refresh_used_table_if_active()
        self.refresh_instrument_tree_if_open()

    def clear_markers(self):
        if self.markers and messagebox.askyesno(
            "Удаление маркеров",
            "Удалить все привязки приборов к текущей схеме?"
        ):
            self.markers = []
            self.canvas_manager.deselect_marker()
            self.canvas_manager.draw_markers()
            self.refresh_used_table_if_active()
            self.refresh_instrument_tree_if_open()

    def get_markers_file_path(self):
        img_path = self.canvas_manager.current_image_path
        return f"{img_path}.markers.json" if img_path else None

    def save_markers(self):
        img = self.canvas_manager.original_image
        if img is None:
            messagebox.showwarning("Нет изображения", "Сначала загрузите схему.")
            return

        file_path = self.get_markers_file_path()
        data = {
            "image": os.path.basename(self.canvas_manager.current_image_path),
            "image_width": img.width,
            "image_height": img.height,
            "markers": self.markers
        }

        try:
            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=4)
            messagebox.showinfo(
                "Сохранение",
                f"Сохранено приборов: {len(self.markers)}\nФайл: {file_path}"
            )
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))

    def load_markers(self):
        self.markers = []
        self.canvas_manager.deselect_marker()
        file_path = self.get_markers_file_path()

        if not file_path or not os.path.exists(file_path):
            self.canvas_manager.draw_markers()
            self.update_table_selector_values()
            self.refresh_used_table_if_active()
            self.refresh_instrument_tree_if_open()
            return

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                data = json.load(file)

            self.markers = data.get("markers", [])
            for marker in self.markers:
                status = marker.get("status", "Рабочий")
                if status not in STATUS_COLORS:
                    status = "Рабочий"
                marker["status"] = status
                marker.setdefault("color", STATUS_COLORS[status])
                marker.setdefault("thickness", DEFAULT_THICKNESS)
                marker.setdefault("radius", DEFAULT_RADIUS)
                marker.setdefault("marker_uid", uuid.uuid4().hex)
                marker["tag"] = DataManager.clean_tag_text(marker.get("tag", ""))

            self.canvas_manager.draw_markers()
            self.update_table_selector_values()
            self.refresh_used_table_if_active()
            self.refresh_instrument_tree_if_open()
            self.status_label.configure(text=f"Загружено привязок: {len(self.markers)}")
        except Exception as e:
            messagebox.showerror("Ошибка загрузки координат", str(e))


class InstrumentTreeWindow(ctk.CTkToplevel):
    """Отдельное окно с деревом данных таблицы.

    Корневые пункты — группы таблицы (те же, что в списке групп главного
    окна), выпадающие подпункты — приборы внутри каждой группы. Основная
    таблица Excel при этом не заменяется и работает как раньше.
    В режиме «Используемые приборы» дерево показывает размещённые приборы,
    сгруппированные по таблице-источнику, с цветом статуса маркера.
    """

    def __init__(self, app):
        super().__init__(app)
        self.app = app

        self.title(TREE_WINDOW_TITLE)
        self.geometry(TREE_WINDOW_SIZE)
        self.minsize(*TREE_WINDOW_MIN_SIZE)
        self.transient(app)

        self.group_items = {}   
        self.row_items = {}     
        self.marker_items = {}   

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_ui()
        self.refresh_tree()

        roots = self.tree.get_children("")
        if roots:
            try:
                self.tree.item(roots[0], open=True)
            except Exception:
                pass

    def _build_ui(self):
        header = ctk.CTkFrame(self)
        header.grid(row=0, column=0, padx=12, pady=(12, 4), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        self.table_label = ctk.CTkLabel(
            header,
            text="Структура таблицы",
            font=("Arial", 16, "bold"),
            anchor="w"
        )
        self.table_label.grid(row=0, column=0, padx=12, pady=6, sticky="w")

        ctk.CTkButton(
            header,
            text="Обновить",
            width=110,
            command=self.refresh_tree
        ).grid(row=0, column=1, padx=(5, 12), pady=6)

        buttons_frame = ctk.CTkFrame(self, fg_color="transparent")
        buttons_frame.grid(row=1, column=0, padx=12, pady=2, sticky="ew")
        buttons_frame.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            buttons_frame,
            text="Развернуть всё",
            height=28,
            command=self.expand_all
        ).grid(row=0, column=0, padx=5, pady=2, sticky="ew")

        ctk.CTkButton(
            buttons_frame,
            text="Свернуть всё",
            height=28,
            command=self.collapse_all
        ).grid(row=0, column=1, padx=5, pady=2, sticky="ew")

        self.info_label = ctk.CTkLabel(
            buttons_frame,
            text="Выберите пункт дерева",
            font=("Arial", 11),
            anchor="center"
        )
        self.info_label.grid(row=0, column=2, padx=5, pady=2, sticky="ew")

        tree_frame = ctk.CTkFrame(self)
        tree_frame.grid(row=2, column=0, padx=12, pady=(4, 12), sticky="nsew")
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Instrument.Treeview",
            font=("Arial", 12),
            rowheight=TREE_ROW_HEIGHT
        )

        self.tree = ttk.Treeview(
            tree_frame,
            show="tree",
            selectmode="browse",
            style="Instrument.Treeview"
        )
        self.tree.grid(row=0, column=0, sticky="nsew")

        y_scroll = tk.Scrollbar(
            tree_frame, orient="vertical", command=self.tree.yview
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=y_scroll.set)

        for status, color in STATUS_COLORS.items():
            self.tree.tag_configure(STATUS_TREE_TAGS[status], foreground=color)
        self.tree.tag_configure("current_group", font=("Arial", 12, "bold"))

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

    def refresh_tree(self):
        """Перестраивает дерево по текущим данным приложения.

        Раскрытые корневые пункты сохраняют своё состояние."""
        open_roots = set()
        for iid in self.tree.get_children(""):
            try:
                if self.tree.item(iid, "open"):
                    open_roots.add(str(self.tree.item(iid, "text")))
            except Exception:
                pass

        children = self.tree.get_children("")
        if children:
            self.tree.delete(*children)
        self.group_items.clear()
        self.row_items.clear()
        self.marker_items.clear()

        app = self.app
        if app.current_table_name == USED_TABLE_NAME:
            self.table_label.configure(text=f"Структура: {USED_TABLE_NAME}")
            self._fill_used_markers_tree(open_roots)
        elif app.current_table_name:
            self.table_label.configure(text=f"Структура: {app.current_table_name}")
            self._fill_grouped_tree(open_roots)
        else:
            self.table_label.configure(text="Структура таблицы")
            self.tree.insert(
                "", "end", iid="empty",
                text="Нет данных — загрузите таблицу", open=False
            )

    def _fill_grouped_tree(self, open_roots):
        app = self.app
        grouped = app.grouped_data
        if not grouped:
            self.tree.insert(
                "", "end", iid="empty",
                text="Нет данных — загрузите таблицу", open=False
            )
            return

        current_group = None
        try:
            current_group = app.group_selector.get()
        except Exception:
            pass

        for group_name, group_df in grouped.items():
            root_iid = f"group_{len(self.group_items)}"
            tags = ("current_group",) if group_name == current_group else ()
            self.tree.insert(
                "", "end", iid=root_iid, text=str(group_name), open=False, tags=tags
            )
            if str(group_name) in open_roots:
                self.tree.item(root_iid, open=True)
            self.group_items[root_iid] = group_name

            for row_index in range(len(group_df)):
                child_iid = f"{root_iid}_row_{row_index}"
                self.tree.insert(
                    root_iid, "end", iid=child_iid,
                    text=self._row_label(group_df, row_index),
                    tags=self._row_status_tags(group_df, row_index)
                )
                self.row_items[child_iid] = (group_name, row_index)

    def _row_label(self, df, row_index):
        """Текст подпункта: обозначение и название прибора из строки."""
        app = self.app
        row = df.iloc[row_index]

        tag_col = app.find_column(
            ["обозначение", "tag", "тег", "позиционное обозначение (тег)"], df
        )
        if tag_col:
            tag = DataManager.format_value(row[tag_col])
        else:
            tag = DataManager.format_value(row.iloc[0])
        tag = DataManager.clean_tag_text(tag)

        name_col = app.find_column([
            "название", "наименование", "наименование оборудования",
            "наименование прибора", "назначение", "модель"
        ], df)
        if name_col:
            name = DataManager.format_value(row[name_col])
        else:
            name = DataManager.format_value(row.iloc[1]) if len(row) > 1 else ""

        parts = []
        if tag:
            parts.append(tag)
        if name and name != tag:
            parts.append(name)
        return " — ".join(parts) if parts else "Без обозначения"

    def _row_status_tags(self, df, row_index):
        """Подкрашивает подпункт цветом статуса, если прибор уже на схеме."""
        app = self.app
        instrument = app.build_instrument_from_row(df, row_index)
        marker_index = app.marker_index_for_instrument(instrument)
        if marker_index is None:
            return ()

        status = app.markers[marker_index].get("status", "Рабочий")
        tag = STATUS_TREE_TAGS.get(status)
        return (tag,) if tag else ()

    def _fill_used_markers_tree(self, open_roots):
        app = self.app
        if not app.markers:
            self.tree.insert(
                "", "end", iid="empty",
                text="Нет размещённых приборов", open=False
            )
            return

        source_roots = {}
        for marker_index, marker in enumerate(app.markers):
            source = str(marker.get("source_table") or "Без источника")
            if source not in source_roots:
                root_iid = f"source_{len(source_roots)}"
                self.tree.insert("", "end", iid=root_iid, text=source, open=False)
                if source in open_roots:
                    self.tree.item(root_iid, open=True)
                source_roots[source] = root_iid

            child_iid = f"{source_roots[source]}_marker_{marker_index}"
            status = marker.get("status", "Рабочий")
            tag = STATUS_TREE_TAGS.get(status)

            display = app.marker_display_name(marker) or "Прибор"
            marker_name = str(marker.get("name", "") or "").strip()
            if marker_name and marker_name != display:
                display = f"{display} — {marker_name}"

            self.tree.insert(
                source_roots[source], "end", iid=child_iid,
                text=display,
                tags=(tag,) if tag else ()
            )
            self.marker_items[child_iid] = marker_index

    def on_tree_select(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return
        iid = selection[0]

        if iid in self.marker_items:
            marker_index = self.marker_items[iid]
            marker = self.app.markers[marker_index]
            self.app.show_marker_in_used_table(marker_index)
            name = self.app.marker_display_name(marker) or "Прибор"
            self.info_label.configure(
                text=f"Прибор {name} найден в таблице и подсвечен на схеме"
            )
            return

        if iid in self.row_items:
            group_name, row_index = self.row_items[iid]
            instrument = self.app.select_instrument_from_tree(group_name, row_index)
            if instrument is not None:
                label = self.tree.item(iid, "text")
                self.info_label.configure(
                    text=f"Выбран прибор: {label} — можно ставить маркер на схему"
                )
            return

        if iid in self.group_items:
            group_name = self.group_items[iid]
            try:
                self.app.group_selector.set(group_name)
            except Exception:
                pass
            self.app.on_group_change(group_name)
            self.info_label.configure(
                text=f"Группа «{group_name}» открыта в основной таблице"
            )

    def expand_all(self):
        for iid in self.tree.get_children(""):
            self.tree.item(iid, open=True)

    def collapse_all(self):
        for iid in self.tree.get_children(""):
            self.tree.item(iid, open=False)
