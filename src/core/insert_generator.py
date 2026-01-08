"""
INSERT SQL 生成器
将查询结果转换为 INSERT SQL 语句
"""
import re
from datetime import datetime, date
from decimal import Decimal
from typing import List, Tuple, Any


class InsertSQLGenerator:
    """INSERT SQL 生成器"""

    def __init__(self, table_name: str, columns: List[str], batch_size: int = 500):
        """
        初始化生成器

        Args:
            table_name: 目标表名
            columns: 列名列表
            batch_size: 每个 INSERT 语句包含的最大行数
        """
        self.table_name = self._sanitize_identifier(table_name)
        self.columns = [self._sanitize_identifier(col) for col in columns]
        self.batch_size = batch_size

    @staticmethod
    def _sanitize_identifier(name: str) -> str:
        """清理标识符（表名、列名）"""
        name = name.strip().strip('`')
        # 如果包含特殊字符或关键字，添加反引号
        if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', name):
            return name
        return f'`{name}`'

    @staticmethod
    def _format_value(value: Any) -> str:
        """
        格式化值，生成 SQL 字面量

        Args:
            value: Python 值

        Returns:
            SQL 字面量字符串
        """
        # NULL 处理
        if value is None:
            return "NULL"

        # 数字类型
        if isinstance(value, (int, float, Decimal)):
            return str(value)

        # 日期时间类型
        if isinstance(value, datetime):
            return f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'"
        if isinstance(value, date):
            return f"'{value.strftime('%Y-%m-%d')}'"

        # 布尔类型
        if isinstance(value, bool):
            return "1" if value else "0"

        # 字符串类型
        str_value = str(value)
        # 转义单引号
        str_value = str_value.replace("'", "''")
        # 转义反斜杠
        str_value = str_value.replace("\\", "\\\\")
        return f"'{str_value}'"

    def generate_row_values(self, row: Tuple) -> str:
        """
        生成单行的 VALUES 部分

        Args:
            row: 数据行元组

        Returns:
            VALUES 字符串，如 (1, 'name', NULL)
        """
        values = [self._format_value(v) for v in row]
        return f"({','.join(values)})"

    def generate_insert_sql(self, rows: List[Tuple]) -> str:
        """
        生成完整的 INSERT SQL 语句

        Args:
            rows: 数据行列表

        Returns:
            INSERT SQL 语句
        """
        if not rows:
            return ""

        columns_str = ','.join(self.columns)
        values_list = [self.generate_row_values(row) for row in rows]
        values_str = ',\n'.join(values_list)

        return f"INSERT INTO {self.table_name} ({columns_str}) VALUES\n{values_str};\n"

    def generate_batch(self, rows: List[Tuple]) -> List[str]:
        """
        分批生成 INSERT SQL 语句

        Args:
            rows: 数据行列表

        Returns:
            INSERT SQL 语句列表
        """
        sql_list = []

        for i in range(0, len(rows), self.batch_size):
            batch = rows[i:i + self.batch_size]
            sql = self.generate_insert_sql(batch)
            if sql:
                sql_list.append(sql)

        return sql_list

    def set_batch_size(self, size: int):
        """设置批次大小"""
        if size <= 0:
            raise ValueError("批次大小必须大于 0")
        self.batch_size = size


class ReplaceSQLGenerator(InsertSQLGenerator):
    """REPLACE INTO 生成器"""

    def generate_insert_sql(self, rows: List[Tuple]) -> str:
        """生成 REPLACE INTO 语句"""
        if not rows:
            return ""

        columns_str = ','.join(self.columns)
        values_list = [self.generate_row_values(row) for row in rows]
        values_str = ',\n'.join(values_list)

        return f"REPLACE INTO {self.table_name} ({columns_str}) VALUES\n{values_str};\n"


class InsertIgnoreSQLGenerator(InsertSQLGenerator):
    """INSERT IGNORE 生成器"""

    def generate_insert_sql(self, rows: List[Tuple]) -> str:
        """生成 INSERT IGNORE 语句"""
        if not rows:
            return ""

        columns_str = ','.join(self.columns)
        values_list = [self.generate_row_values(row) for row in rows]
        values_str = ',\n'.join(values_list)

        return f"INSERT IGNORE INTO {self.table_name} ({columns_str}) VALUES\n{values_str};\n"
