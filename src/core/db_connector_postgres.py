"""
PostgreSQL 数据库连接器
"""
from typing import Dict, Any
from contextlib import contextmanager


class PostgreSQLConnector:
    """PostgreSQL 连接器"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        """
        初始化 PostgreSQL 连接

        Args:
            host: 主机地址
            port: 端口 (默认 5432)
            user: 用户名
            password: 密码
            database: 数据库名
        """
        self.config = {
            'host': host,
            'port': port,
            'user': user,
            'password': password,
            'database': database,
        }
        self._connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            import psycopg2
            # 如果没有指定数据库，则不传递 database 参数
            database = self.config.get('database', '')
            connect_params = {
                'host': self.config.get('host', 'localhost'),
                'port': self.config.get('port', 5432),
                'user': self.config.get('user'),
                'password': self.config.get('password'),
            }

            # 只有在指定了数据库时才添加 database 参数
            if database:
                connect_params['database'] = database

            self._connection = psycopg2.connect(**connect_params)
            return True, "连接成功"
        except ImportError:
            return False, "缺少依赖：请安装 psycopg2-binary\n运行: pip install psycopg2-binary"
        except Exception as e:
            return False, f"连接失败: {str(e)}"

    def disconnect(self):
        """断开数据库连接"""
        if self._connection:
            try:
                if self.is_connected():
                    self._connection.close()
            except Exception:
                pass
            finally:
                self._connection = None

    def is_connected(self) -> bool:
        """检查是否已连接"""
        if self._connection is None:
            return False
        try:
            # psycopg2 的连接状态检查
            return not self._connection.closed
        except Exception:
            return False

    @contextmanager
    def get_cursor(self):
        """获取数据库游标（上下文管理器）"""
        cursor = self._connection.cursor()
        try:
            yield cursor
        finally:
            cursor.close()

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

            with self.get_cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                if result and result[0] == 1:
                    return True, "连接测试成功"
                return False, "连接测试失败"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"

    def get_database_type(self) -> str:
        """返回数据库类型"""
        return "PostgreSQL"
