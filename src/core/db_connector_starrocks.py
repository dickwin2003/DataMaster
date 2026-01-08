"""
StarRocks 数据库连接器
"""
import pymysql
from typing import Dict, Any
from .db_connector import DBConnector


class StarRocksConnector(DBConnector):
    """StarRocks 连接器 (使用 MySQL 协议)"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str = ""):
        config = {
            'host': host,
            'port': port,
            'user': user,
            'password': password,
            'database': database,
            'charset': 'utf8mb4'
        }
        super().__init__(config)
    
    def get_database_type(self) -> str:
        """返回数据库类型"""
        return "StarRocks"
