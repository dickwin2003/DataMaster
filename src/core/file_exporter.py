"""
文件导出模块
负责将生成的 SQL 写入文件
"""
import os
from pathlib import Path
from typing import Callable, Optional
from .insert_generator import InsertSQLGenerator


class FileExporter:
    """SQL 文件导出器"""

    def __init__(
        self,
        output_path: str,
        generator: InsertSQLGenerator,
        encoding: str = 'utf-8',
        split_size: Optional[int] = None
    ):
        """
        初始化导出器

        Args:
            output_path: 输出文件路径
            generator: INSERT SQL 生成器
            encoding: 文件编码
            split_size: 分割大小（行数），None 表示不分割
        """
        self.output_path = Path(output_path)
        self.generator = generator
        self.encoding = encoding
        self.split_size = split_size
        self._current_file_index = 1
        self._current_line_count = 0
        self._total_exported = 0

    def _get_current_file_path(self) -> Path:
        """获取当前写入文件路径"""
        if self.split_size is None:
            return self.output_path

        # 分割文件：data.sql -> data_1.sql, data_2.sql, ...
        stem = self.output_path.stem
        suffix = self.output_path.suffix
        return self.output_path.parent / f"{stem}_{self._current_file_index}{suffix}"

    def _open_file(self, mode: str = 'w'):
        """打开文件"""
        path = self._get_current_file_path()
        return open(path, mode, encoding=self.encoding)

    def write_header(self, header: str = ""):
        """写入文件头部注释"""
        if not header:
            header = f"-- Generated at: {self._get_timestamp()}\n"
            header += f"-- Table: {self.generator.table_name}\n"
            header += f"-- Columns: {', '.join(self.generator.columns)}\n\n"

        with self._open_file('w') as f:
            f.write(header)

    @staticmethod
    def _get_timestamp() -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def write_batch(self, rows: list, progress_callback: Optional[Callable[[int, int], None]] = None):
        """
        写入一批数据

        Args:
            rows: 数据行列表
            progress_callback: 进度回调函数 (current, total)
        """
        if not rows:
            return

        sql_list = self.generator.generate_batch(rows)

        for sql in sql_list:
            # 检查是否需要分割文件
            if self.split_size and self._current_line_count >= self.split_size:
                self._current_file_index += 1
                self._current_line_count = 0
                # 写入新文件头部
                self.write_header()

            mode = 'a' if self._current_line_count > 0 or self._current_file_index > 1 else 'w'

            with self._open_file(mode) as f:
                f.write(sql)

                # 估算行数（粗略计算）
                self._current_line_count += sql.count('\n')

            self._total_exported += len(rows)

            # 触发进度回调
            if progress_callback:
                progress_callback(self._total_exported, -1)

    def finalize(self) -> dict:
        """
        完成导出，返回统计信息

        Returns:
            统计信息字典
        """
        return {
            'total_exported': self._total_exported,
            'output_file': str(self._get_current_file_path()),
            'file_count': self._current_file_index if self.split_size else 1
        }


class StreamExporter:
    """流式导出器（适合大数据量）"""

    def __init__(
        self,
        output_path: str,
        table_name: str,
        columns: list,
        batch_size: int = 500,
        encoding: str = 'utf-8'
    ):
        """
        初始化流式导出器

        Args:
            output_path: 输出文件路径
            table_name: 表名
            columns: 列名列表
            batch_size: 每个 INSERT 的行数
            encoding: 文件编码
        """
        self.output_path = Path(output_path)
        self.table_name = table_name
        self.columns = columns
        self.batch_size = batch_size
        self.encoding = encoding
        self._total_exported = 0

        from .insert_generator import InsertSQLGenerator
        self.generator = InsertSQLGenerator(table_name, columns, batch_size)

    def export_from_cursor(
        self,
        cursor,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> dict:
        """
        从数据库游标流式导出

        Args:
            cursor: 数据库游标
            progress_callback: 进度回调函数 (current, total)

        Returns:
            统计信息字典
        """
        with open(self.output_path, 'w', encoding=self.encoding) as f:
            # 写入头部
            f.write(f"-- Generated at: {FileExporter._get_timestamp()}\n")
            f.write(f"-- Table: {self.table_name}\n")
            f.write(f"-- Columns: {', '.join(self.columns)}\n\n")

            while True:
                rows = cursor.fetchmany(self.batch_size)
                if not rows:
                    break

                sql = self.generator.generate_insert_sql(rows)
                f.write(sql)

                self._total_exported += len(rows)

                if progress_callback:
                    progress_callback(self._total_exported, -1)

        return {
            'total_exported': self._total_exported,
            'output_file': str(self.output_path),
            'file_count': 1
        }
