"""
跨库 SQL 执行器 - 支持在 SQL 中使用连接名称作为数据库前缀
例如: SELECT * FROM 127.tb1 或 INSERT INTO ee.table1 SELECT * FROM 127.tb1
"""
import re
from typing import Dict, List, Tuple, Optional, Any
import sys
from pathlib import Path

# Import language manager for translations
sys.path.insert(0, str(Path(__file__).parent.parent))
from i18n.language_manager import language_manager


class CrossDBSQLExecutor:
    """跨库 SQL 执行器"""
    
    def __init__(self, active_connectors: Dict[str, Any], current_connector: Any):
        """
        初始化跨库执行器
        
        Args:
            active_connectors: 活动连接字典 {连接名: connector}
            current_connector: 当前默认连接
        """
        self.active_connectors = active_connectors
        self.current_connector = current_connector
    
    def parse_cross_db_references(self, sql: str) -> List[Tuple[str, str, str]]:
        """
        解析 SQL 中的跨库引用
        支持两种格式:
        1. 连接名.表名 (例如: 127.tb1)
        2. 连接名.数据库名.表名 (例如: aws.flight_data.airport)
        
        Args:
            sql: SQL 语句
            
        Returns:
            [(连接名, 数据库名, 表名), ...] 列表
            如果是两段式，数据库名为空字符串
        """
        # 匹配三段式: 连接名.数据库名.表名
        pattern_three = r'\b([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)\b'
        matches_three = re.findall(pattern_three, sql)
        
        # 匹配两段式: 连接名.表名
        pattern_two = r'\b([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)\b'
        matches_two = re.findall(pattern_two, sql)
        
        # 过滤掉 SQL 关键字
        sql_keywords = {'information_schema', 'performance_schema', 'mysql', 'sys'}
        
        references = []
        
        # 处理三段式引用
        for conn_name, db_name, table_name in matches_three:
            if conn_name in self.active_connectors and conn_name.lower() not in sql_keywords:
                references.append((conn_name, db_name, table_name))
        
        # 处理两段式引用（排除已经匹配的三段式）
        three_part_prefixes = set([f"{c}.{d}" for c, d, t in matches_three])
        for conn_name, second_part in matches_two:
            prefix = f"{conn_name}.{second_part}"
            # 如果不是三段式的一部分，且是已知连接
            if prefix not in three_part_prefixes and conn_name in self.active_connectors and conn_name.lower() not in sql_keywords:
                references.append((conn_name, '', second_part))
        
        return references
    
    def is_cross_db_query(self, sql: str) -> bool:
        """
        判断是否是跨库查询
        
        Args:
            sql: SQL 语句
            
        Returns:
            True 如果包含跨库引用
        """
        # 检查是否是 DuckDB 的文件路径查询（包含引号的文件路径）
        # 匹配模式: FROM '路径' 或 FROM "路径"
        import re
        if re.search(r"FROM\s+['\"].*?[/\\].*?['\"]", sql, re.IGNORECASE):
            return False
        
        # 检查是否是 DuckDB 的 read_* 函数调用
        if 'read_csv_auto(' in sql or 'read_parquet(' in sql or 'read_json_auto(' in sql:
            return False
        
        references = self.parse_cross_db_references(sql)
        return len(references) > 0
    
    def execute_cross_db_query(self, sql: str) -> Tuple[bool, Any, str]:
        """
        执行跨库查询 - 支持所有 SQL 操作
        
        Args:
            sql: SQL 语句
            
        Returns:
            (成功, 结果, 错误信息)
        """
        try:
            # 解析跨库引用
            references = self.parse_cross_db_references(sql)
            
            if not references:
                return False, None, "未检测到跨库引用"
            
            # 获取涉及的所有连接
            involved_connections = set([conn_name for conn_name, _, _ in references])
            
            # 检查所有连接是否都已激活
            for conn_name in involved_connections:
                if conn_name not in self.active_connectors:
                    return False, None, f"连接 '{conn_name}' 未激活，请先连接该数据库"
            
            # 判断查询类型
            sql_upper = sql.strip().upper()
            
            if sql_upper.startswith('SELECT'):
                return self._execute_cross_db_select(sql, references)
            elif sql_upper.startswith('INSERT'):
                return self._execute_cross_db_insert(sql, references)
            elif sql_upper.startswith('CREATE'):
                return self._execute_cross_db_create(sql, references)
            elif sql_upper.startswith('UPDATE'):
                return self._execute_cross_db_update(sql, references)
            elif sql_upper.startswith('DELETE'):
                return self._execute_cross_db_delete(sql, references)
            elif sql_upper.startswith('DROP'):
                return self._execute_cross_db_drop(sql, references)
            elif sql_upper.startswith('ALTER'):
                return self._execute_cross_db_alter(sql, references)
            elif sql_upper.startswith('TRUNCATE'):
                return self._execute_cross_db_truncate(sql, references)
            else:
                # 其他 SQL 语句，尝试通用执行
                return self._execute_cross_db_generic(sql, references)
                
        except Exception as e:
            return False, None, f"执行跨库查询失败: {str(e)}"
    
    def _execute_cross_db_select(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """
        执行跨库 SELECT 查询
        
        策略：
        1. 如果只涉及一个连接，直接在该连接执行（替换连接名前缀）
        2. 如果涉及多个连接，需要先从各个连接获取数据，然后在内存中合并
        """
        # 获取涉及的连接
        involved_connections = set([conn_name for conn_name, _, _ in references])
        
        if len(involved_connections) == 1:
            # 单连接查询，直接替换前缀执行
            conn_name = list(involved_connections)[0]
            
            # 检查连接是否存在
            if conn_name not in self.active_connectors:
                return False, None, f"连接 '{conn_name}' 未激活"
            
            connector = self.active_connectors[conn_name]
            
            # 检查连接是否有效
            if not connector:
                return False, None, f"连接 '{conn_name}' 对象无效"
            
            # 替换 SQL 中的连接名前缀
            modified_sql = sql
            for ref_conn, db_name, table_name in references:
                if ref_conn == conn_name:
                    # 移除连接名前缀（支持两段式和三段式）
                    if db_name:
                        # 三段式: connection.database.table -> database.table
                        modified_sql = modified_sql.replace(f"{ref_conn}.{db_name}.{table_name}", f"{db_name}.{table_name}")
                    else:
                        # 两段式: connection.table -> table
                        modified_sql = modified_sql.replace(f"{ref_conn}.{table_name}", table_name)
            
            # 执行查询
            try:
                conn = connector.get_connection()
                if not conn:
                    return False, None, f"无法获取连接 '{conn_name}' 的数据库连接"
                
                cursor = conn.cursor()
                cursor.execute(modified_sql)
                
                # 获取结果
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                rows = cursor.fetchall()
                
                cursor.close()
                
                return True, (columns, rows), ""
            except Exception as e:
                return False, None, f"查询失败: {str(e)}"
        else:
            # 多连接查询，暂不支持复杂的 JOIN
            return False, None, "暂不支持跨多个连接的复杂查询，请使用跨库传输功能"
    
    def _execute_cross_db_insert(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """
        执行跨库 INSERT ... SELECT 语句
        
        例如: INSERT INTO 127.tb1 SELECT * FROM ee.无标题
        """
        try:
            # 解析 INSERT 和 SELECT 部分
            insert_match = re.search(r'INSERT\s+INTO\s+([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)', 
                                    sql, re.IGNORECASE)
            
            if not insert_match:
                return False, None, "无法解析 INSERT INTO 目标表"
            
            target_conn = insert_match.group(1)
            target_table = insert_match.group(2)
            
            # 检查目标连接
            if target_conn not in self.active_connectors:
                return False, None, f"目标连接 '{target_conn}' 未激活"
            
            # 尝试从连接配置中获取默认数据库
            target_db = None
            target_connector = self.active_connectors[target_conn]
            if hasattr(target_connector, '_database') and target_connector._database:
                target_db = target_connector._database
            
            # 提取 SELECT 部分
            select_match = re.search(r'SELECT\s+.+', sql, re.IGNORECASE | re.DOTALL)
            if not select_match:
                return False, None, "无法解析 SELECT 查询"
            
            select_sql = select_match.group(0)
            
            # 解析 SELECT 中的表引用
            select_references = self.parse_cross_db_references(select_sql)
            
            if not select_references:
                return False, None, "SELECT 语句中未找到跨库表引用"
            
            # 获取源连接
            source_connections = set([conn_name for conn_name, _, _ in select_references])
            
            if len(source_connections) > 1:
                return False, None, "SELECT 语句中不能引用多个连接的表"
            
            source_conn = list(source_connections)[0]
            
            # 从源连接查询数据
            source_connector = self.active_connectors[source_conn]
            
            # 替换 SELECT SQL 中的连接前缀
            modified_select = select_sql
            for ref_conn, db_name, table_name in select_references:
                if ref_conn == source_conn:
                    if db_name:
                        modified_select = modified_select.replace(f"{ref_conn}.{db_name}.{table_name}", f"{db_name}.{table_name}")
                    else:
                        modified_select = modified_select.replace(f"{ref_conn}.{table_name}", table_name)
            
            # 执行 SELECT
            source_connection = source_connector.get_connection()
            source_cursor = source_connection.cursor()
            source_cursor.execute(modified_select)
            
            columns = [desc[0] for desc in source_cursor.description]
            rows = source_cursor.fetchall()
            source_cursor.close()
            
            if not rows:
                return True, 0, "源查询无数据，未插入任何行"
            
            # 插入到目标连接
            target_connection = target_connector.get_connection()
            target_cursor = target_connection.cursor()
            
            # 如果有默认数据库，先切换到该数据库
            if target_db:
                try:
                    target_cursor.execute(f"USE `{target_db}`")
                except Exception as e:
                    target_cursor.close()
                    return False, None, f"切换到数据库 '{target_db}' 失败: {str(e)}"
            
            # 构建 INSERT 语句
            placeholders = ', '.join(['?' if hasattr(target_connector, 'get_database_type') 
                                     and target_connector.get_database_type() in ['SQLite', 'DuckDB']
                                     else '%s'] * len(columns))
            
            # MySQL 不支持 INSERT INTO database.table 语法，必须先 USE database
            # 所以这里只使用表名
            table_name_only = f"`{target_table}`"
            insert_sql = f"INSERT INTO {table_name_only} ({', '.join(columns)}) VALUES ({placeholders})"
            
            # 批量插入
            target_cursor.executemany(insert_sql, rows)
            target_connection.commit()
            
            affected_rows = len(rows)
            target_cursor.close()
            
            return True, affected_rows, f"成功插入 {affected_rows} 行数据"
            
        except Exception as e:
            return False, None, f"执行跨库 INSERT 失败: {str(e)}"
    
    def _execute_cross_db_create(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """
        执行跨库 CREATE TABLE ... AS SELECT
        
        例如: CREATE TABLE 127.t1 AS SELECT * FROM ee.无标题
        """
        try:
            # 解析 CREATE TABLE 目标 - 支持三段式和两段式
            # 先尝试三段式: connection.database.table
            create_match_three = re.search(r'CREATE\s+TABLE\s+([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)', 
                                    sql, re.IGNORECASE)
            
            if create_match_three:
                target_conn = create_match_three.group(1)
                target_db = create_match_three.group(2)
                target_table = create_match_three.group(3)
            else:
                # 尝试两段式: connection.table
                create_match_two = re.search(r'CREATE\s+TABLE\s+([a-zA-Z0-9_\u4e00-\u9fa5]+)\.([a-zA-Z0-9_\u4e00-\u9fa5]+)', 
                                        sql, re.IGNORECASE)
                
                if not create_match_two:
                    return False, None, "无法解析 CREATE TABLE 目标表"
                
                target_conn = create_match_two.group(1)
                target_table = create_match_two.group(2)
                
                # 尝试从连接配置中获取默认数据库
                target_db = None
                if target_conn in self.active_connectors:
                    target_connector = self.active_connectors[target_conn]
                    # 尝试从连接器获取配置的数据库
                    if hasattr(target_connector, '_database') and target_connector._database:
                        target_db = target_connector._database
            
            # 检查目标连接
            if target_conn not in self.active_connectors:
                return False, None, f"目标连接 '{target_conn}' 未激活"
            
            # 检查是否有 AS SELECT
            if 'AS SELECT' in sql.upper() or 'AS\nSELECT' in sql.upper():
                # CREATE TABLE ... AS SELECT 语句
                select_match = re.search(r'AS\s+SELECT\s+.+', sql, re.IGNORECASE | re.DOTALL)
                if not select_match:
                    return False, None, "无法解析 SELECT 部分"
                
                select_sql = 'SELECT' + select_match.group(0)[9:]  # 去掉 "AS "
                
                # 检查 SELECT 是否包含 DuckDB 文件路径（引号包裹的路径）
                has_file_path = re.search(r"FROM\s+['\"].*?[/\\].*?['\"]", select_sql, re.IGNORECASE)
                
                if has_file_path:
                    # DuckDB 文件路径查询，直接在目标连接执行完整的 CREATE TABLE AS SELECT
                    target_connector = self.active_connectors[target_conn]
                    if not target_connector:
                        return False, None, f"目标连接 '{target_conn}' 对象无效"
                    
                    target_connection = target_connector.get_connection()
                    if not target_connection:
                        return False, None, f"无法获取目标连接 '{target_conn}' 的数据库连接"
                    
                    target_cursor = target_connection.cursor()
                    
                    # 如果指定了数据库，先切换到该数据库
                    if target_db:
                        try:
                            target_cursor.execute(f"USE `{target_db}`")
                        except Exception as e:
                            target_cursor.close()
                            return False, None, f"切换到数据库 '{target_db}' 失败: {str(e)}"
                    
                    # MySQL 不支持 CREATE TABLE database.table 语法，必须先 USE database
                    # 所以这里只使用表名
                    table_name_only = f"`{target_table}`"
                    
                    # 构建完整的 CREATE TABLE AS SELECT 语句
                    create_sql = f"CREATE TABLE {table_name_only} AS {select_sql}"
                    
                    try:
                        target_cursor.execute(create_sql)
                        target_connection.commit()
                        
                        # 获取创建的行数
                        target_cursor.execute(f"SELECT COUNT(*) FROM {table_name_only}")
                        row_count = target_cursor.fetchone()[0]
                        target_cursor.close()
                        
                        return True, row_count, f"成功创建表 {target_table} 并插入 {row_count} 行数据"
                    except Exception as e:
                        target_cursor.close()
                        return False, None, f"创建表失败: {str(e)}"
                
                # 解析 SELECT 中的表引用（非文件路径）
                select_references = self.parse_cross_db_references(select_sql)
                
                if select_references:
                    # 跨库 CREATE TABLE AS SELECT
                    source_connections = set([conn_name for conn_name, db_name, table_name in select_references])
                    
                    if len(source_connections) > 1:
                        return False, None, "SELECT 语句中不能引用多个连接的表"
                    
                    source_conn = list(source_connections)[0]
                    
                    # 检查源连接
                    if source_conn not in self.active_connectors:
                        return False, None, f"源连接 '{source_conn}' 未激活"
                    
                    # 从源连接查询数据
                    source_connector = self.active_connectors[source_conn]
                    
                    # 检查连接是否有效
                    if not source_connector:
                        return False, None, f"源连接 '{source_conn}' 对象无效"
                    
                    modified_select = select_sql
                    for ref_conn, db_name, table_name in select_references:
                        if ref_conn == source_conn:
                            # 替换三段式或两段式引用
                            if db_name:
                                modified_select = modified_select.replace(f"{ref_conn}.{db_name}.{table_name}", f"{db_name}.{table_name}")
                            else:
                                modified_select = modified_select.replace(f"{ref_conn}.{table_name}", table_name)
                    
                    # 执行 SELECT
                    source_connection = source_connector.get_connection()
                    if not source_connection:
                        return False, None, f"无法获取源连接 '{source_conn}' 的数据库连接"
                    
                    source_cursor = source_connection.cursor()
                    source_cursor.execute(modified_select)
                    
                    # 获取列信息（包括类型）
                    columns = []
                    column_types = []
                    for desc in source_cursor.description:
                        col_name = desc[0]
                        col_type = desc[1] if len(desc) > 1 else None
                        columns.append(col_name)
                        column_types.append((col_name, col_type, desc))
                    
                    rows = source_cursor.fetchall()
                    source_cursor.close()
                    
                    # 在目标连接创建表并插入数据
                    target_connector = self.active_connectors[target_conn]
                    
                    # 检查目标连接是否有效
                    if not target_connector:
                        return False, None, f"目标连接 '{target_conn}' 对象无效"
                    
                    target_connection = target_connector.get_connection()
                    if not target_connection:
                        return False, None, f"无法获取目标连接 '{target_conn}' 的数据库连接"
                    
                    target_cursor = target_connection.cursor()
                    
                    # 如果指定了数据库，先切换到该数据库
                    if target_db:
                        try:
                            target_cursor.execute(f"USE `{target_db}`")
                        except Exception as e:
                            target_cursor.close()
                            return False, None, f"切换到数据库 '{target_db}' 失败: {str(e)}"
                    
                    # MySQL 不支持 CREATE TABLE database.table 语法，必须先 USE database
                    # 所以这里只使用表名
                    table_name_only = f"`{target_table}`"
                    
                    # 构建 CREATE TABLE 语句（根据源表列类型）
                    col_defs = []
                    for col_name, col_type, desc in column_types:
                        # 根据数据类型代码映射到 SQL 类型
                        sql_type = self._map_column_type(col_type, desc)
                        col_defs.append(f"`{col_name}` {sql_type}")
                    
                    create_sql = f"CREATE TABLE {table_name_only} ({', '.join(col_defs)})"
                    target_cursor.execute(create_sql)
                    
                    # 插入数据
                    if rows:
                        placeholders = ', '.join(['?' if hasattr(target_connector, 'get_database_type') 
                                                 and target_connector.get_database_type() in ['SQLite', 'DuckDB']
                                                 else '%s'] * len(columns))
                        insert_sql = f"INSERT INTO {table_name_only} ({', '.join(columns)}) VALUES ({placeholders})"
                        target_cursor.executemany(insert_sql, rows)
                    
                    target_connection.commit()
                    target_cursor.close()
                    
                    return True, len(rows), f"成功创建表 {target_table} 并插入 {len(rows)} 行数据"
                else:
                    # 本地 CREATE TABLE AS SELECT
                    return self._execute_single_connection(sql, target_conn, references)
            else:
                # 普通 CREATE TABLE 语句
                return self._execute_single_connection(sql, target_conn, references)
                
        except Exception as e:
            return False, None, f"执行跨库 CREATE 失败: {str(e)}"
    
    def _execute_cross_db_update(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行跨库 UPDATE 语句"""
        return self._execute_single_connection_dml(sql, references, 'UPDATE')
    
    def _execute_cross_db_delete(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行跨库 DELETE 语句"""
        return self._execute_single_connection_dml(sql, references, 'DELETE')
    
    def _execute_cross_db_drop(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行跨库 DROP 语句"""
        return self._execute_single_connection_dml(sql, references, 'DROP')
    
    def _execute_cross_db_alter(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行跨库 ALTER 语句"""
        return self._execute_single_connection_dml(sql, references, 'ALTER')
    
    def _execute_cross_db_truncate(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行跨库 TRUNCATE 语句"""
        return self._execute_single_connection_dml(sql, references, 'TRUNCATE')
    
    def _execute_cross_db_generic(self, sql: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """执行通用跨库 SQL 语句"""
        return self._execute_single_connection_dml(sql, references, 'GENERIC')
    
    def _execute_single_connection(self, sql: str, conn_name: str, references: List[Tuple[str, str, str]]) -> Tuple[bool, Any, str]:
        """
        在单个连接上执行 SQL（替换连接名前缀）
        """
        try:
            # 检查连接是否存在
            if conn_name not in self.active_connectors:
                return False, None, f"连接 '{conn_name}' 未激活"
            
            connector = self.active_connectors[conn_name]
            
            # 检查连接是否有效
            if not connector:
                return False, None, f"连接 '{conn_name}' 对象无效"
            
            # 替换 SQL 中的连接名前缀
            modified_sql = sql
            for ref_conn, db_name, table_name in references:
                if ref_conn == conn_name:
                    # 支持两段式和三段式
                    if db_name:
                        modified_sql = modified_sql.replace(f"{ref_conn}.{db_name}.{table_name}", f"{db_name}.{table_name}")
                    else:
                        modified_sql = modified_sql.replace(f"{ref_conn}.{table_name}", table_name)
            
            # 执行 SQL
            connection = connector.get_connection()
            if not connection:
                return False, None, f"无法获取连接 '{conn_name}' 的数据库连接"
            
            cursor = connection.cursor()
            cursor.execute(modified_sql)
            connection.commit()
            
            affected_rows = cursor.rowcount if hasattr(cursor, 'rowcount') else 0
            cursor.close()
            
            return True, affected_rows, f"执行成功，影响 {affected_rows} 行"
            
        except Exception as e:
            return False, None, f"执行失败: {str(e)}"
    
    def _execute_single_connection_dml(self, sql: str, references: List[Tuple[str, str, str]], operation: str) -> Tuple[bool, Any, str]:
        """
        执行单连接的 DML/DDL 操作
        """
        try:
            # 获取涉及的连接
            involved_connections = set([conn_name for conn_name, _, _ in references])
            
            if len(involved_connections) != 1:
                return False, None, f"{operation} 语句只能涉及一个连接的表"
            
            conn_name = list(involved_connections)[0]
            
            # 检查连接是否存在
            if conn_name not in self.active_connectors:
                return False, None, f"连接 '{conn_name}' 未激活"
            
            connector = self.active_connectors[conn_name]
            
            # 检查连接是否有效
            if not connector:
                return False, None, f"连接 '{conn_name}' 对象无效"
            
            # 替换 SQL 中的连接名前缀
            modified_sql = sql
            for ref_conn, db_name, table_name in references:
                if ref_conn == conn_name:
                    # 支持两段式和三段式
                    if db_name:
                        modified_sql = modified_sql.replace(f"{ref_conn}.{db_name}.{table_name}", f"{db_name}.{table_name}")
                    else:
                        modified_sql = modified_sql.replace(f"{ref_conn}.{table_name}", table_name)
            
            # 执行 SQL
            connection = connector.get_connection()
            if not connection:
                return False, None, f"无法获取连接 '{conn_name}' 的数据库连接"
            
            cursor = connection.cursor()
            cursor.execute(modified_sql)
            connection.commit()
            
            affected_rows = cursor.rowcount if hasattr(cursor, 'rowcount') else 0
            cursor.close()
            
            return True, affected_rows, f"{operation} 执行成功，影响 {affected_rows} 行"
            
        except Exception as e:
            return False, None, f"执行 {operation} 失败: {str(e)}"
    
    def get_cross_db_info(self, sql: str) -> str:
        """
        获取跨库查询的信息（用于显示）
        
        Args:
            sql: SQL 语句
            
        Returns:
            信息字符串
        """
        references = self.parse_cross_db_references(sql)
        
        if not references:
            return ""
        
        involved_connections = set([conn_name for conn_name, _, _ in references])
        
        info_parts = []
        info_parts.append(f"🔄 跨库查询 - 涉及 {len(involved_connections)} 个连接:")
        
        for conn_name in involved_connections:
            # 收集该连接的所有表引用（支持两段式和三段式）
            tables = []
            for c, db, table in references:
                if c == conn_name:
                    if db:
                        tables.append(f"{db}.{table}")
                    else:
                        tables.append(table)
            # Use translation for connection status
            if conn_name in self.active_connectors:
                status = language_manager.translate('status_connected_simple')
            else:
                status = language_manager.translate('status_not_connected').replace('⚠ ', '✗ ')
            info_parts.append(f"  • {conn_name}: {', '.join(tables)} ({status})")
        
        return '\n'.join(info_parts)
    
    def _map_column_type(self, col_type, desc) -> str:
        """
        映射列类型到 SQL 类型
        
        Args:
            col_type: 列类型代码
            desc: cursor.description 中的列描述元组
            
        Returns:
            SQL 类型字符串
        """
        # 获取列的显示大小（如果有）
        display_size = desc[2] if len(desc) > 2 else None
        precision = desc[4] if len(desc) > 4 else None
        scale = desc[5] if len(desc) > 5 else None
        
        # 常见的 Python DB-API 类型代码映射
        # 参考: https://www.python.org/dev/peps/pep-0249/
        import sys
        
        # 尝试导入 MySQLdb 类型常量
        try:
            import MySQLdb.constants.FIELD_TYPE as FIELD_TYPE
            type_map = {
                FIELD_TYPE.TINY: 'TINYINT',
                FIELD_TYPE.SHORT: 'SMALLINT',
                FIELD_TYPE.LONG: 'INT',
                FIELD_TYPE.LONGLONG: 'BIGINT',
                FIELD_TYPE.FLOAT: 'FLOAT',
                FIELD_TYPE.DOUBLE: 'DOUBLE',
                FIELD_TYPE.DECIMAL: f'DECIMAL({precision},{scale})' if precision and scale else 'DECIMAL(10,2)',
                FIELD_TYPE.DATE: 'DATE',
                FIELD_TYPE.DATETIME: 'DATETIME',
                FIELD_TYPE.TIMESTAMP: 'TIMESTAMP',
                FIELD_TYPE.TIME: 'TIME',
                FIELD_TYPE.YEAR: 'YEAR',
                FIELD_TYPE.STRING: f'VARCHAR({display_size})' if display_size and display_size < 65535 else 'TEXT',
                FIELD_TYPE.VAR_STRING: f'VARCHAR({display_size})' if display_size and display_size < 65535 else 'TEXT',
                FIELD_TYPE.BLOB: 'TEXT',
                FIELD_TYPE.TINY_BLOB: 'TEXT',
                FIELD_TYPE.MEDIUM_BLOB: 'MEDIUMTEXT',
                FIELD_TYPE.LONG_BLOB: 'LONGTEXT',
            }
            
            if col_type in type_map:
                return type_map[col_type]
        except ImportError:
            pass
        
        # 如果没有类型信息或无法识别，使用通用类型
        if display_size:
            if display_size > 65535:
                return 'TEXT'
            elif display_size > 255:
                return f'VARCHAR({min(display_size, 65535)})'
            else:
                return f'VARCHAR({max(display_size, 255)})'
        
        # 默认使用 TEXT 类型以支持长字符串
        return 'TEXT'
