"""
INSIGHT AI
通用数据读取模块 V0.3

支持 CSV、XLSX、JSON、TXT 文件。
不依赖 pandas，不调用 AI 模型。
"""

import csv
import json
import io
from pathlib import Path

from openpyxl import load_workbook


SUPPORTED_FORMATS = {".csv", ".xlsx", ".json", ".txt"}


def decode_text(file_bytes):
    """自动尝试常见中文文本编码。"""

    encodings = ["utf-8-sig", "gb18030"]

    for encoding in encodings:
        try:
            return file_bytes.decode(encoding), encoding
        except UnicodeDecodeError:
            continue

    raise ValueError("无法识别文件编码，请转换为 UTF-8 格式。")


def validate_headers(headers):
    """检查表头是否存在空白或重复字段。"""

    if not headers:
        raise ValueError("文件没有有效表头。")

    headers = [
        str(value).strip() if value is not None else ""
        for value in headers
    ]

    if any(not value for value in headers):
        raise ValueError("文件中存在空白列名。")

    if len(headers) != len(set(headers)):
        raise ValueError("文件中存在重复列名。")

    return headers


def read_csv(file_bytes):
    """读取 CSV 数据。"""

    text, encoding = decode_text(file_bytes)

    reader = csv.reader(io.StringIO(text, newline=""))

    headers = validate_headers(next(reader, []))

    rows = []

    for line_number, values in enumerate(reader, start=2):

        if not values:
            continue

        if len(values) != len(headers):
            raise ValueError(
                f"CSV 第 {line_number} 行的字段数量与表头不一致。"
            )

        rows.append(dict(zip(headers, values)))

    return {
        "data_type": "tabular",
        "columns": headers,
        "rows": rows,
        "encoding": encoding
    }


def read_excel(file_bytes):
    """读取 Excel 当前活动工作表。"""

    workbook = load_workbook(
        io.BytesIO(file_bytes),
        read_only=True,
        data_only=True
    )

    try:
        sheet = workbook.active

        iterator = sheet.iter_rows(values_only=True)

        headers = validate_headers(next(iterator, []))

        rows = []

        for values in iterator:

            if all(value is None for value in values):
                continue

            rows.append(dict(zip(headers, values)))

        return {
            "data_type": "tabular",
            "columns": headers,
            "rows": rows,
            "sheet_name": sheet.title,
            "available_sheets": workbook.sheetnames
        }

    finally:
        workbook.close()


def read_json(file_bytes):
    """读取 JSON 结构化数据。"""

    text, encoding = decode_text(file_bytes)

    data = json.loads(text)

    if isinstance(data, list) and all(
        isinstance(item, dict) for item in data
    ):

        columns = list(dict.fromkeys(
            key
            for item in data
            for key in item.keys()
        ))

        return {
            "data_type": "tabular",
            "columns": columns,
            "rows": data,
            "encoding": encoding
        }

    return {
        "data_type": "structured",
        "content": data,
        "encoding": encoding
    }


def read_txt(file_bytes):
    """读取访谈记录及其他纯文本资料。"""

    text, encoding = decode_text(file_bytes)

    return {
        "data_type": "text",
        "content": text,
        "character_count": len(text),
        "encoding": encoding
    }


def load_data(file_name, file_bytes):
    """统一的数据文件读取入口。"""

    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise ValueError(
            f"暂不支持 {extension} 格式。"
            "请选择 CSV、XLSX、JSON 或 TXT 文件。"
        )

    if not file_bytes:
        raise ValueError("上传的文件为空。")

    readers = {
        ".csv": read_csv,
        ".xlsx": read_excel,
        ".json": read_json,
        ".txt": read_txt
    }

    result = readers[extension](file_bytes)

    result["file_name"] = file_name
    result["file_format"] = extension
    result["file_size_bytes"] = len(file_bytes)

    if result["data_type"] == "tabular":
        result["row_count"] = len(result["rows"])
        result["column_count"] = len(result["columns"])

    return result
