import os
import re
import sqlite3
import pandas as pd


class DataManager:
    def __init__(self):
        self.sql_conn = None
        self.excel_file_path = None
        self.current_database_type = None
        self.current_source_path = None
        self.base_tables = []

    def close_connection(self):
        if self.sql_conn:
            self.sql_conn.close()
            self.sql_conn = None

    @staticmethod
    def format_value(value):
        if pd.isna(value):
            return ""
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    @staticmethod
    def clean_tag_text(tag):
        text = str(tag or "").strip()
        if re.fullmatch(r"(?i)строка\s*\d+", text):
            return ""
        return text
    @staticmethod
    def sanitize_sql_script(sql_text):
        sql_text = re.sub(r'/\*![0-9]*.*?\*/;?', '', sql_text, flags=re.DOTALL)
        sql_text = sql_text.replace('`', '"')
        sql_text = re.sub(
            r'\)\s*(ENGINE|DEFAULT CHARSET|CHARSET|COLLATE|AUTO_INCREMENT|ROW_FORMAT)\b[^;]*;',
            ');', sql_text, flags=re.IGNORECASE
        )
        for pattern in (
            r'\bAUTO_INCREMENT\b', r'\bUNSIGNED\b', r'\bCHARACTER SET\s+\w+',
            r'\bCOLLATE\s+\w+', r'\bON UPDATE CURRENT_TIMESTAMP\b'
        ):
            sql_text = re.sub(pattern, '', sql_text, flags=re.IGNORECASE)
        sql_text = re.sub(r'\bint\(\d+\)', 'INTEGER', sql_text, flags=re.IGNORECASE)

        cleaned_lines = []
        skip_prefixes = (
            "SET ", "LOCK TABLES", "UNLOCK TABLES",
            "USE ", "CREATE DATABASE", "DROP DATABASE"
        )
        for line in sql_text.splitlines():
            if line.strip().upper().startswith(skip_prefixes):
                continue
            cleaned_lines.append(line)
        return "\n".join(cleaned_lines)

    @staticmethod
    def read_sql_file_with_encoding(file_path):
        for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
            try:
                with open(file_path, "r", encoding=encoding) as file:
                    return file.read()
            except UnicodeDecodeError:
                continue
        raise ValueError("Не удалось определить кодировку SQL-файла.")

    def load_excel_file(self, file_path):
        self.close_connection()
        self.excel_file_path = file_path
        self.current_source_path = file_path
        self.current_database_type = "excel"

        with pd.ExcelFile(file_path) as excel_file:
            sheet_names = excel_file.sheet_names

        if not sheet_names:
            raise ValueError("В Excel-файле нет листов.")

        self.base_tables = sheet_names
        return sheet_names

    def load_sql_file(self, file_path):
        self.close_connection()
        extension = os.path.splitext(file_path)[1].lower()

        if extension == ".sql":
            self.sql_conn = sqlite3.connect(":memory:")
            raw_script = self.read_sql_file_with_encoding(file_path)
            cleaned_script = self.sanitize_sql_script(raw_script)
            self.sql_conn.executescript(cleaned_script)
        else:
            self.sql_conn = sqlite3.connect(file_path)

        self.current_database_type = "sqlite"
        self.current_source_path = file_path
        self.excel_file_path = None

        cursor = self.sql_conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = [row[0] for row in cursor.fetchall()]

        if not tables:
            raise ValueError("В базе данных не найдены таблицы.")

        self.base_tables = tables
        return tables


    def get_raw_table(self, table_name):
        if self.current_database_type == "excel":
            return pd.read_excel(self.excel_file_path, sheet_name=table_name)
        elif self.current_database_type == "sqlite":
            safe_name = table_name.replace('"', '""')
            return pd.read_sql_query(f'SELECT * FROM "{safe_name}"', self.sql_conn)
        return pd.DataFrame()
    @staticmethod
    def group_dataframe_by_first_column(df):
        if df is None or df.empty:
            return {}

        groups_list = []
        current_tag = None
        current_rows = []

        for idx, row in df.iterrows():
            raw_first_val = row.iloc[0]
            tag_val = "" if pd.isna(raw_first_val) else str(raw_first_val).strip()

            if not tag_val:
                if current_rows:
                    groups_list.append((current_tag, current_rows))
                    current_tag = None
                    current_rows = []
                continue

            if current_tag is None:
                current_tag = tag_val
                current_rows = [row]
            elif tag_val == current_tag:
                current_rows.append(row)
            else:
                groups_list.append((current_tag, current_rows))
                current_tag = tag_val
                current_rows = [row]

        if current_rows:
            groups_list.append((current_tag, current_rows))

        grouped_dict = {}
        name_counter = {}

        for tag, rows in groups_list:
            sub_df = pd.DataFrame(rows).reset_index(drop=True)

            if sub_df.shape[1] > 1:
                raw_name = sub_df.iloc[0, 1]
                base_title = "" if pd.isna(raw_name) else str(raw_name).strip()
            else:
                base_title = ""

            if not base_title:
                base_title = tag or "Без названия"

            if base_title in grouped_dict:
                name_counter[base_title] = name_counter.get(base_title, 1) + 1
                unique_title = f"{base_title} ({tag} #{name_counter[base_title]})"
            else:
                name_counter[base_title] = 1
                unique_title = base_title

            grouped_dict[unique_title] = sub_df

        return grouped_dict

