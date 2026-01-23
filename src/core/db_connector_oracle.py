"""
Oracle 数据库连接器
"""
from typing import Dict, Any, Optional
from contextlib import contextmanager


class OracleConnector:
    """Oracle 连接器"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str, service_name: Optional[str] = None):
        """
        初始化 Oracle 连接

        Args:
            host: 主机地址
            port: 端口 (默认 1521)
            user: 用户名
            password: 密码
            database: 服务名 (service_name) 或 SID
            service_name: 可选，指定使用服务名而不是 SID
        """
        self.config = {
            'host': host,
            'port': port,
            'user': user,
            'password': password,
            'database': database,
            'service_name': service_name,
        }
        self._connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            import cx_Oracle

            # 配置 Oracle 客户端（如果需要）
            # cx_Oracle.init_oracle_client()  # 如需要可取消注释

            host = self.config.get('host', 'localhost')
            port = self.config.get('port', 1521)
            user = self.config.get('user', '')
            password = self.config.get('password', '')
            service_name = self.config.get('service_name')
            sid = self.config.get('database', '')

            # 构建连接字符串
            # 优先使用 service_name，如果没有则使用 SID
            if service_name:
                dsn = cx_Oracle.makedsn(host, port, service_name=service_name)
            else:
                dsn = cx_Oracle.makedsn(host, port, sid=sid)

            # 创建连接
            self._connection = cx_Oracle.connect(user, password, dsn)

            return True, "连接成功"
        except ImportError:
            return False, "缺少依赖：请安装 cx_Oracle\n运行: pip install cx_Oracle\n\n注意：还需要安装 Oracle Instant Client"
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
            # cx_Oracle 的连接状态检查
            return self._connection.is_connected()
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
                cursor.execute("SELECT 1 FROM DUAL")
                result = cursor.fetchone()
                if result and result[0] == 1:
                    return True, "连接测试成功"
                return False, "连接测试失败"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"

    def get_database_type(self) -> str:
        """返回数据库类型"""
        return "Oracle"
