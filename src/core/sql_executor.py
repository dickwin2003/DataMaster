"""
SQL 执行模块
负责执行 SQL 查询并返回结果
"""
import re
from typing import List, Tuple, Optional, Generator
from .db_connector import DBConnector


class SQLExecutor:
    """SQL 执行器"""

    @staticmethod
    def validate_sql(sql: str) -> tuple[bool, str]:
        """
        验证 SQL 基本格式

        Args:
            sql: SQL 语句

        Returns:
            (是否有效, 错误信息)
        """
        if not sql or not sql.strip():
            return False, "SQL 语句不能为空"

        # 基本验证：只检查是否为空
        # 允许所有类型的 SQL 操作：SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, SHOW, DESCRIBE 等
        return True, ""

    @staticmethod
    def extract_table_name(sql: str) -> Optional[str]:
        """
        从 SQL 中提取表名（简单实现）

        Args:
            sql: SQL 语句

        Returns:
            表名或 None
        """
        # 移除换行和多余空格
        sql = re.sub(r'\s+', ' ', sql.strip())

        # 匹配 FROM 或 INTO 后的表名
        patterns = [
            r'FROM\s+([`\w]+)(?:\s+|$|,)',  # FROM table
            r'FROM\s+([`\w]+)\.([`\w]+)',     # FROM db.table
            r'INTO\s+([`\w]+)(?:\s+|$)',      # INSERT INTO
        ]

        for pattern in patterns:
            match = re.search(pattern, sql, re.IGNORECASE)
            if match:
                # 如果是 db.table 格式，返回 table 部分
                groups = match.groups()
                return groups[-1].strip('`')

        return None

    def __init__(self, connector: DBConnector):
        """
        初始化 SQL 执行器

        Args:
            connector: 数据库连接器
        """
        self.connector = connector
        self.columns: List[str] = []
        self._cursor = None

    def execute(self, sql: str) -> tuple[bool, str]:
        """
        执行 SQL 查询

        Args:
            sql: SQL 语句

        Returns:
            (是否成功, 消息或错误信息)
        """
        # 验证 SQL
        is_valid, error_msg = self.validate_sql(sql)
        if not is_valid:
            return False, error_msg

        try:
            # 直接从连接获取游标，不使用上下文管理器
            connection = self.connector.get_connection()
            cursor = connection.cursor()
            cursor.execute(sql)

            # 获取列名
            self.columns = [desc[0] for desc in cursor.description] if cursor.description else []
            self._cursor = cursor

            # 判断是否是 DML 操作
            sql_upper = sql.strip().upper()
            is_dml = any(sql_upper.startswith(op) for op in ['INSERT', 'UPDATE', 'DELETE', 'REPLACE', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE'])
            
            if is_dml:
                # 对于 DML/DDL 操作，提交事务
                try:
                    connection.commit()
                except:
                    pass  # 某些数据库不需要显式提交
                
                row_count = cursor.rowcount if cursor.rowcount >= 0 else 0
                return True, f"执行成功，影响 {row_count} 行"
            else:
                # SELECT 查询
                row_count = cursor.rowcount
                return True, f"查询成功，共 {row_count} 行（如果为 -1 表示无法获取行数）"

        except Exception as e:
            return False, f"执行失败: {str(e)}"

    def fetch_columns(self) -> List[str]:
        """获取查询结果的列名"""
        return self.columns

    def fetch_batch(self, batch_size: int = 500) -> Optional[List[Tuple]]:
        """
        批量获取查询结果

        Args:
            batch_size: 批次大小

        Returns:
            一批数据，如果没有更多数据则返回 None
        """
        if self._cursor is None:
            return None

        rows = self._cursor.fetchmany(batch_size)
        if not rows:
            return None
        return rows

    def fetch_all(self) -> List[Tuple]:
        """获取所有查询结果"""
        if self._cursor is None:
            return []
        return self._cursor.fetchall()

    def reset(self):
        """重置执行器状态"""
        if self._cursor:
            self._cursor.close()
        self._cursor = None
        self.columns = []
