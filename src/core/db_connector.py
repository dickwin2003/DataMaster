"""
数据库连接模块
支持 MySQL，后续可扩展其他数据库
"""
import pymysql
from typing import Optional, Dict, Any
from contextlib import contextmanager


class DBConnector:
    """数据库连接器基类"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化数据库连接配置

        Args:
            config: 数据库配置字典
                - host: 主机地址
                - port: 端口
                - user: 用户名
                - password: 密码
                - database: 数据库名
                - charset: 字符集 (默认 utf8mb4)
        """
        self.config = config
        self._connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            # 如果没有指定数据库，则不传递 database 参数
            database = self.config.get('database', '')
            connect_params = {
                'host': self.config.get('host', 'localhost'),
                'port': self.config.get('port', 3306),
                'user': self.config.get('user'),
                'password': self.config.get('password'),
                'charset': self.config.get('charset', 'utf8mb4'),
                'cursorclass': pymysql.cursors.Cursor,
                'autocommit': True,  # 启用自动提交，避免事务隔离级别导致的数据不一致问题
                'connect_timeout': 30,  # 连接超时设置为30秒
                'read_timeout': 60,  # 读取超时设置为60秒
                'write_timeout': 60,  # 写入超时设置为60秒
            }

            # 只有在指定了数据库时才添加 database 参数
            if database:
                connect_params['database'] = database

            self._connection = pymysql.connect(**connect_params)

            # 连接成功后，设置标准的 SQL_MODE 和字符集
            with self.get_cursor() as cursor:
                # 设置宽松的 SQL_MODE（与其他客户端保持一致）
                cursor.execute("SET SESSION sql_mode = ''")

                # 设置字符集为 utf8mb4
                cursor.execute("SET NAMES 'utf8mb4'")

                # 设置时区
                cursor.execute("SET SESSION time_zone = '+8:00'")

            return True, "连接成功"
        except Exception as e:
            return False, f"连接失败: {str(e)}"

    def disconnect(self):
        """断开数据库连接"""
        if self._connection:
            try:
                # 检查连接是否仍然打开
                if self.is_connected():
                    self._connection.close()
            except Exception:
                # 连接可能已经关闭，忽略错误
                pass
            finally:
                self._connection = None

    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self._connection is not None and self._connection.open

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
        return "MySQL"


class MySQLConnector(DBConnector):
    """MySQL 连接器"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        config = {
            'host': host,
            'port': port,
            'user': user,
            'password': password,
            'database': database,
            'charset': 'utf8mb4'
        }
        super().__init__(config)
