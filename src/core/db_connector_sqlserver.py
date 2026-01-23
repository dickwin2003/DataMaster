"""
SQL Server 数据库连接器
"""
from typing import Dict, Any
from contextlib import contextmanager


class SQLServerConnector:
    """SQL Server 连接器"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        """
        初始化 SQL Server 连接

        Args:
            host: 主机地址
            port: 端口 (默认 1433)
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
            import pyodbc

            # 构建连接字符串
            host = self.config.get('host', 'localhost')
            port = self.config.get('port', 1433)
            user = self.config.get('user', '')
            password = self.config.get('password', '')
            database = self.config.get('database', '')

            # 构建 ODBC 连接字符串
            # 支持用户名/密码认证和 Windows 集成认证
            if user and password:
                # 使用用户名密码认证
                conn_str = (
                    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                    f"SERVER={host},{port};"
                    f"UID={user};"
                    f"PWD={password};"
                )
                if database:
                    conn_str += f"DATABASE={database};"
            else:
                # 使用 Windows 集成认证
                conn_str = (
                    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                    f"SERVER={host},{port};"
                    f"Trusted_Connection=yes;"
                )
                if database:
                    conn_str += f"DATABASE={database};"

            # 设置超时和加密选项
            conn_str += "Timeout=30;Encrypt=no;TrustServerCertificate=yes;"

            self._connection = pyodbc.connect(conn_str)
            return True, "连接成功"
        except ImportError:
            return False, "缺少依赖：请安装 pyodbc\n运行: pip install pyodbc"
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
            # pyodbc 的连接状态检查
            # 尝试执行简单查询来检查连接
            cursor = self._connection.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True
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
        return "SQL Server"
