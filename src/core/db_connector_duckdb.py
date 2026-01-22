"""
DuckDB 数据库连接器
支持读取 Excel、CSV、Parquet 等文件
"""
import duckdb
from typing import Optional, Dict, Any
from pathlib import Path


class DuckDBConnector:
    """DuckDB 连接器"""

    def __init__(self, database_path: str = ":memory:"):
        """
        初始化 DuckDB 连接

        Args:
            database_path: DuckDB 数据库文件路径，默认为内存数据库
        """
        self.database_path = database_path
        self._connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            self._connection = duckdb.connect(self.database_path)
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
    
    def load_excel(self, file_path: str, table_name: str = None, sheet_name: str = None):
        """
        加载 Excel 文件到 DuckDB

        Args:
            file_path: Excel 文件路径
            table_name: 表名，默认使用文件名
            sheet_name: 工作表名称，默认第一个
        """
        if not self.is_connected():
            return False, "未连接到数据库"
        
        try:
            import pandas as pd
            import re
            
            # 生成表名
            if table_name is None:
                table_name = Path(file_path).stem
            
            # 确保表名合法（只包含字母、数字、下划线）
            table_name = re.sub(r'[^a-zA-Z0-9_]', '_', table_name)
            if not table_name or table_name[0].isdigit():
                table_name = 't_' + table_name
            
            # 读取 Excel 文件
            if sheet_name:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
            else:
                df = pd.read_excel(file_path)
            
            # 使用 DuckDB 的 DataFrame 支持
            self._connection.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM df")
            
            # 验证表是否创建成功
            result = self._connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            row_count = result[0] if result else 0
            
            return True, f"成功加载 Excel 文件到表 {table_name}，共 {row_count} 行"
        except ImportError:
            return False, "缺少依赖：请安装 pandas 和 openpyxl\n运行: pip install pandas openpyxl"
        except Exception as e:
            return False, f"加载 Excel 失败: {str(e)}"
    
    def load_csv(self, file_path: str, table_name: str = None):
        """
        加载 CSV 文件到 DuckDB（创建视图）

        Args:
            file_path: CSV 文件路径
            table_name: 视图名，默认使用文件名
        """
        if not self.is_connected():
            return False, "未连接到数据库"
        
        try:
            import re
            
            # 生成视图名
            if table_name is None:
                table_name = Path(file_path).stem
            
            # 确保视图名合法（保留中文字符）
            # 只替换特殊字符，保留字母、数字、下划线和中文
            table_name = re.sub(r'[^\w\u4e00-\u9fa5]', '_', table_name)
            if not table_name or table_name[0].isdigit():
                table_name = 't_' + table_name
            
            # 转换为绝对路径并处理反斜杠
            # DuckDB 在 Windows 上需要使用双反斜杠或正斜杠
            abs_path = str(Path(file_path).absolute()).replace('\\', '\\\\')

            # 创建视图而不是表，这样可以像普通表一样使用
            query = f"CREATE OR REPLACE VIEW {table_name} AS SELECT * FROM read_csv_auto('{abs_path}')"
            self._connection.execute(query)
            
            # 验证视图是否创建成功
            result = self._connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            row_count = result[0] if result else 0
            
            return True, f"成功加载 CSV 文件到视图 {table_name}，共 {row_count} 行"
        except Exception as e:
            return False, f"加载 CSV 失败: {str(e)}"
    
    def load_parquet(self, file_path: str, table_name: str = None):
        """
        加载 Parquet 文件到 DuckDB（创建视图）

        Args:
            file_path: Parquet 文件路径
            table_name: 视图名，默认使用文件名
        """
        if not self.is_connected():
            return False, "未连接到数据库"
        
        try:
            import re
            
            # 生成视图名
            if table_name is None:
                table_name = Path(file_path).stem
            
            # 确保视图名合法（保留中文字符）
            table_name = re.sub(r'[^\w\u4e00-\u9fa5]', '_', table_name)
            if not table_name or table_name[0].isdigit():
                table_name = 't_' + table_name
            
            # 转换为绝对路径并处理反斜杠
            # DuckDB 在 Windows 上需要使用双反斜杠或正斜杠
            abs_path = str(Path(file_path).absolute()).replace('\\', '\\\\')

            # 创建视图而不是表
            query = f"CREATE OR REPLACE VIEW {table_name} AS SELECT * FROM read_parquet('{abs_path}')"
            self._connection.execute(query)
            
            # 验证视图是否创建成功
            result = self._connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            row_count = result[0] if result else 0
            
            return True, f"成功加载 Parquet 文件到视图 {table_name}，共 {row_count} 行"
        except Exception as e:
            return False, f"加载 Parquet 失败: {str(e)}"
    
    def get_database_type(self) -> str:
        """返回数据库类型"""
        return "DuckDB"
