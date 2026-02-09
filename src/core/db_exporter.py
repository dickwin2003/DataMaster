"""
数据库导出模块
支持导出数据库结构（DDL）和数据（DML）
"""
from typing import List, Dict, Any, Optional
from datetime import datetime


class DatabaseExporter:
    """数据库导出器"""

    def __init__(self, connector):
        """
        初始化导出器

        Args:
            connector: 数据库连接器
        """
        self.connector = connector
        self.db_type = "MySQL"
        if hasattr(connector, 'get_database_type'):
            self.db_type = connector.get_database_type()

    def get_all_tables(self, database: str) -> List[str]:
        """
        获取数据库中所有表

        Args:
            database: 数据库名

        Returns:
            表名列表
        """
        conn = self.connector.get_connection()
        cursor = conn.cursor()

        try:
            if self.db_type in ['MySQL', 'StarRocks']:
                cursor.execute(f"USE `{database}`")
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            elif self.db_type == 'SQLite':
                cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
                tables = [row[0] for row in cursor.fetchall()]
            elif self.db_type == 'DuckDB':
                cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'")
                tables = [row[0] for row in cursor.fetchall()]
            else:
                tables = []
            return tables
        finally:
            cursor.close()

    def get_create_table_sql(self, database: str, table: str) -> str:
        """
        获取创建表的 SQL 语句

        Args:
            database: 数据库名
            table: 表名

        Returns:
            CREATE TABLE SQL 语句
        """
        conn = self.connector.get_connection()
        cursor = conn.cursor()

        try:
            if self.db_type in ['MySQL', 'StarRocks']:
                cursor.execute(f"USE `{database}`")
                cursor.execute(f"SHOW CREATE TABLE `{table}`")
                result = cursor.fetchone()
                if result:
                    return result[1] + ";\n"
                return f"-- 无法获取表 {table} 的结构\n"
            elif self.db_type == 'SQLite':
                cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}'")
                result = cursor.fetchone()
                if result:
                    return result[0] + ";\n"
                return f"-- 无法获取表 {table} 的结构\n"
            elif self.db_type == 'DuckDB':
                # DuckDB 不直接支持 SHOW CREATE TABLE，需要从元数据构建
                cursor.execute(f"DESCRIBE {table}")
                columns = cursor.fetchall()
                col_defs = []
                for col in columns:
                    col_name = col[0]
                    col_type = col[1]
                    nullable = "NOT NULL" if col[2] == "NO" else ""
                    col_defs.append(f"    {col_name} {col_type} {nullable}".strip())
                columns_str = ",\n".join(col_defs)
                return f"CREATE TABLE {table} (\n{columns_str}\n);\n"
            else:
                return f"-- 不支持的数据库类型: {self.db_type}\n"
        finally:
            cursor.close()

    def get_table_data(self, database: str, table: str) -> List[tuple]:
        """
        获取表的所有数据

        Args:
            database: 数据库名
            table: 表名

        Returns:
            数据行列表
        """
        conn = self.connector.get_connection()
        cursor = conn.cursor()

        try:
            if self.db_type in ['MySQL', 'StarRocks']:
                cursor.execute(f"USE `{database}`")
                cursor.execute(f"SELECT * FROM `{table}`")
            elif self.db_type == 'PostgreSQL':
                cursor.execute(f'SELECT * FROM "{table}"')
            else:
                cursor.execute(f"SELECT * FROM {table}")
            return cursor.fetchall()
        finally:
            cursor.close()

    def get_table_columns(self, database: str, table: str) -> List[str]:
        """
        获取表的列名

        Args:
            database: 数据库名
            table: 表名

        Returns:
            列名列表
        """
        conn = self.connector.get_connection()
        cursor = conn.cursor()

        try:
            if self.db_type in ['MySQL', 'StarRocks']:
                cursor.execute(f"USE `{database}`")
                cursor.execute(f"DESCRIBE `{table}`")
                columns = [row[0] for row in cursor.fetchall()]
            elif self.db_type == 'SQLite':
                cursor.execute(f"PRAGMA table_info('{table}')")
                columns = [row[1] for row in cursor.fetchall()]
            elif self.db_type == 'DuckDB':
                cursor.execute(f"DESCRIBE {table}")
                columns = [row[0] for row in cursor.fetchall()]
            else:
                columns = []
            return columns
        finally:
            cursor.close()

    def export_schema(self, database: str, include_drop: bool = True) -> str:
        """
        导出数据库结构（DDL）

        Args:
            database: 数据库名
            include_drop: 是否包含 DROP TABLE 语句

        Returns:
            完整的 DDL SQL 脚本
        """
        sql_lines = []
        sql_lines.append(f"-- ================================================")
        sql_lines.append(f"-- 数据库结构导出")
        sql_lines.append(f"-- 数据库: {database}")
        sql_lines.append(f"-- 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        sql_lines.append(f"-- 数据库类型: {self.db_type}")
        sql_lines.append(f"-- ================================================\n")

        if self.db_type in ['MySQL', 'StarRocks']:
            sql_lines.append(f"CREATE DATABASE IF NOT EXISTS `{database}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n")
            sql_lines.append(f"USE `{database}`;\n")

        tables = self.get_all_tables(database)

        for table in tables:
            if include_drop:
                if self.db_type in ['MySQL', 'StarRocks']:
                    sql_lines.append(f"DROP TABLE IF EXISTS `{table}`;")
                else:
                    sql_lines.append(f"DROP TABLE IF EXISTS {table};")
                sql_lines.append("")

            create_sql = self.get_create_table_sql(database, table)
            sql_lines.append(create_sql)
            sql_lines.append("")

        return "\n".join(sql_lines)

    def export_schema_and_data(self, database: str, batch_size: int = 500) -> str:
        """
        导出数据库结构和数据（DDL + DML）

        Args:
            database: 数据库名
            batch_size: 每个 INSERT 语句的批次大小

        Returns:
            完整的 SQL 脚本（结构 + 数据）
        """
        from .insert_generator import InsertSQLGenerator

        sql_lines = []
        sql_lines.append(f"-- ================================================")
        sql_lines.append(f"-- 数据库结构和数据导出")
        sql_lines.append(f"-- 数据库: {database}")
        sql_lines.append(f"-- 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        sql_lines.append(f"-- 数据库类型: {self.db_type}")
        sql_lines.append(f"-- ================================================\n")

        if self.db_type in ['MySQL', 'StarRocks']:
            sql_lines.append(f"CREATE DATABASE IF NOT EXISTS `{database}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n")
            sql_lines.append(f"USE `{database}`;\n")
            sql_lines.append("SET FOREIGN_KEY_CHECKS = 0;\n")

        tables = self.get_all_tables(database)

        for table in tables:
            # 导出表结构
            if self.db_type in ['MySQL', 'StarRocks']:
                sql_lines.append(f"--")
                sql_lines.append(f"-- 表结构: {table}")
                sql_lines.append(f"--")
                sql_lines.append(f"DROP TABLE IF EXISTS `{table}`;")
            else:
                sql_lines.append(f"DROP TABLE IF EXISTS {table};")

            create_sql = self.get_create_table_sql(database, table)
            sql_lines.append(create_sql)

            # 导出表数据
            columns = self.get_table_columns(database, table)
            if columns:
                rows = self.get_table_data(database, table)

                if rows:
                    sql_lines.append(f"--")
                    sql_lines.append(f"-- 表数据: {table} ({len(rows)} 行)")
                    sql_lines.append(f"--")

                    generator = InsertSQLGenerator(table, columns, batch_size)
                    insert_sqls = generator.generate_batch(rows)

                    for insert_sql in insert_sqls:
                        sql_lines.append(insert_sql)

            sql_lines.append("")

        if self.db_type in ['MySQL', 'StarRocks']:
            sql_lines.append("SET FOREIGN_KEY_CHECKS = 1;\n")

        return "\n".join(sql_lines)

    def save_to_file(self, sql_content: str, file_path: str) -> bool:
        """
        保存 SQL 内容到文件

        Args:
            sql_content: SQL 内容
            file_path: 文件路径

        Returns:
            是否保存成功
        """
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(sql_content)
            return True
        except Exception as e:
            print(f"保存文件失败: {e}")
            return False
