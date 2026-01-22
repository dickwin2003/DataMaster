"""
SQLite 数据库连接器
"""
import sqlite3
from typing import Optional, Dict, Any
from pathlib import Path


class SQLiteConnector:
    """SQLite 连接器"""

    def __init__(self, database_path: str):
        """
        初始化 SQLite 连接

        Args:
            database_path: SQLite 数据库文件路径
        """
        self.database_path = database_path
        self._connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            # 启用线程安全模式，允许在不同线程中使用连接
            self._connection = sqlite3.connect(self.database_path, check_same_thread=False)
            return True, "连接成功"
        except Exception as e:
            return False, f"连接失败: {str(e)}"

    def disconnect(self):
        """断开数据库连接"""
        if self._connection:
            try:
                self._connection.close()
            except Exception:
                # 连接可能已经关闭，忽略错误
                pass
            finally:
                self._connection = None

    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self._connection is not None

    def get_connection(self):
        """获取原始连接对象"""
        return self._connection

    def test_connection(self) -> tuple[bool, str]:
        """测试数据库连接"""
        try:
            if not self.is_connected():
                success, msg = self.connect()
                if not success:
                    return False, msg

            cursor = self._connection.cursor()
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            cursor.close()
            if result and result[0] == 1:
                return True, "连接测试成功"
            return False, "连接测试失败"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"
    
    def get_database_type(self) -> str:
        """返回数据库类型"""
        return "SQLite"
