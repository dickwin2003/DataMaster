"""
配置管理器 - 使用 SQLite 数据库存储所有配置信息
"""
import sqlite3
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime


class ConfigManager:
    """配置管理器 - 使用 SQLite 存储配置"""
    
    def __init__(self, db_path: str = None):
        """
        初始化配置管理器

        Args:
            db_path: 数据库文件路径，默认为用户 AppData 目录
        """
        if db_path is None:
            # 使用用户 AppData 目录，确保配置在程序关闭后仍然保留
            # PyInstaller 打包后，程序内部路径是临时的，不能用于存储配置
            import os
            if os.name == 'nt':  # Windows
                appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
                config_dir = Path(appdata) / 'DataTool'
            else:  # macOS/Linux
                config_dir = Path.home() / '.datatool'

            config_dir.mkdir(parents=True, exist_ok=True)
            db_path = config_dir / "metadata.db"

        self.db_path = str(db_path)
        self._init_database()
    
    def _init_database(self):
        """初始化数据库表结构"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        # 创建连接配置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS connections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                db_type TEXT NOT NULL,
                host TEXT,
                port INTEGER,
                user TEXT,
                password TEXT,
                database TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建 AI 配置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ai_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                api_url TEXT NOT NULL,
                api_key TEXT NOT NULL,
                model TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建应用设置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建查询历史表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS query_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                connection_name TEXT,
                sql_text TEXT NOT NULL,
                execution_time_ms INTEGER,
                row_count INTEGER,
                status TEXT DEFAULT 'success',
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 迁移：为旧表添加缺失的列
        try:
            cursor.execute("SELECT status FROM query_history LIMIT 1")
        except:
            cursor.execute("ALTER TABLE query_history ADD COLUMN status TEXT DEFAULT 'success'")
        
        try:
            cursor.execute("SELECT error_message FROM query_history LIMIT 1")
        except:
            cursor.execute("ALTER TABLE query_history ADD COLUMN error_message TEXT")
        
        # 创建 SQL 任务表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sql_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL,
                sql_content TEXT NOT NULL,
                description TEXT,
                connection_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建常用字段片段表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS common_snippets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snippet_name TEXT NOT NULL,
                snippet_content TEXT NOT NULL,
                description TEXT,
                category TEXT DEFAULT 'general',
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 插入默认常用片段
        cursor.execute('SELECT COUNT(*) FROM common_snippets')
        if cursor.fetchone()[0] == 0:
            default_snippets = [
                ('今天日期', "date_format(create_time,'%Y-%m-%d')='2026-01-08'", '匹配今天的日期', 'date', 1),
                ('昨天日期', "date_format(create_time,'%Y-%m-%d')=date_sub(curdate(),interval 1 day)", '匹配昨天的日期', 'date', 2),
                ('本月', "date_format(create_time,'%Y-%m')='2026-01'", '匹配本月', 'date', 3),
                ('最近7天', "create_time >= date_sub(curdate(),interval 7 day)", '最近7天的数据', 'date', 4),
                ('最近30天', "create_time >= date_sub(curdate(),interval 30 day)", '最近30天的数据', 'date', 5),
                ('非空', "column_name IS NOT NULL AND column_name != ''", '字段非空', 'condition', 6),
                ('为空', "column_name IS NULL OR column_name = ''", '字段为空', 'condition', 7),
                ('模糊查询', "column_name LIKE '%keyword%'", '模糊匹配', 'condition', 8),
                ('IN查询', "column_name IN ('value1','value2','value3')", 'IN条件', 'condition', 9),
                ('范围查询', "column_name BETWEEN 'start' AND 'end'", '范围条件', 'condition', 10),
            ]
            cursor.executemany('''
                INSERT INTO common_snippets (snippet_name, snippet_content, description, category, sort_order)
                VALUES (?, ?, ?, ?, ?)
            ''', default_snippets)
        
        conn.commit()
        conn.close()
    
    # ==================== 连接配置管理 ====================
    
    def get_all_connections(self) -> Dict[str, Dict[str, Any]]:
        """获取所有连接配置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM connections ORDER BY name')
        rows = cursor.fetchall()
        
        connections = {}
        for row in rows:
            name = row['name']
            connections[name] = {
                'name': row['name'],
                'db_type': row['db_type'],
                'host': row['host'],
                'port': row['port'],
                'user': row['user'],
                'password': row['password'],
                'database': row['database']
            }
        
        conn.close()
        return connections
    
    def get_connection(self, name: str) -> Optional[Dict[str, Any]]:
        """获取指定连接配置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM connections WHERE name = ?', (name,))
        row = cursor.fetchone()
        
        if row:
            result = {
                'name': row['name'],
                'db_type': row['db_type'],
                'host': row['host'],
                'port': row['port'],
                'user': row['user'],
                'password': row['password'],
                'database': row['database']
            }
        else:
            result = None
        
        conn.close()
        return result
    
    def save_connection(self, connection_data: Dict[str, Any]) -> bool:
        """保存连接配置（新增或更新）"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            # 检查是否已存在
            cursor.execute('SELECT id FROM connections WHERE name = ?', (connection_data['name'],))
            existing = cursor.fetchone()
            
            if existing:
                # 更新
                cursor.execute('''
                    UPDATE connections 
                    SET db_type = ?, host = ?, port = ?, user = ?, 
                        password = ?, database = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE name = ?
                ''', (
                    connection_data.get('db_type', 'MySQL'),
                    connection_data.get('host'),
                    connection_data.get('port'),
                    connection_data.get('user'),
                    connection_data.get('password'),
                    connection_data.get('database'),
                    connection_data['name']
                ))
            else:
                # 新增
                cursor.execute('''
                    INSERT INTO connections (name, db_type, host, port, user, password, database)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    connection_data['name'],
                    connection_data.get('db_type', 'MySQL'),
                    connection_data.get('host'),
                    connection_data.get('port'),
                    connection_data.get('user'),
                    connection_data.get('password'),
                    connection_data.get('database')
                ))
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"保存连接失败: {e}")
            return False
        finally:
            conn.close()
    
    def delete_connection(self, name: str) -> bool:
        """删除连接配置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM connections WHERE name = ?', (name,))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"删除连接失败: {e}")
            return False
        finally:
            conn.close()
    
    def rename_connection(self, old_name: str, new_name: str) -> bool:
        """重命名连接"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('UPDATE connections SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE name = ?', 
                         (new_name, old_name))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"重命名连接失败: {e}")
            return False
        finally:
            conn.close()
    
    # ==================== AI 配置管理 ====================
    
    def get_ai_config(self) -> Optional[Dict[str, str]]:
        """获取 AI 配置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM ai_config ORDER BY id DESC LIMIT 1')
        row = cursor.fetchone()
        
        if row:
            result = {
                'api_url': row['api_url'],
                'api_key': row['api_key'],
                'model': row['model']
            }
        else:
            result = None
        
        conn.close()
        return result
    
    def save_ai_config(self, config: Dict[str, str]) -> bool:
        """保存 AI 配置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            # 删除旧配置
            cursor.execute('DELETE FROM ai_config')
            
            # 插入新配置
            cursor.execute('''
                INSERT INTO ai_config (api_url, api_key, model)
                VALUES (?, ?, ?)
            ''', (config['api_url'], config['api_key'], config['model']))
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"保存 AI 配置失败: {e}")
            return False
        finally:
            conn.close()
    
    # ==================== 应用设置管理 ====================
    
    def get_setting(self, key: str, default: str = None) -> Optional[str]:
        """获取应用设置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('SELECT value FROM app_settings WHERE key = ?', (key,))
        row = cursor.fetchone()
        
        result = row[0] if row else default
        conn.close()
        return result
    
    def save_setting(self, key: str, value: str) -> bool:
        """保存应用设置"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO app_settings (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            ''', (key, value))
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"保存设置失败: {e}")
            return False
        finally:
            conn.close()
    
    # ==================== 查询历史管理 ====================
    
    def add_query_history(self, connection_name: str, sql_text: str, 
                         execution_time_ms: int = None, row_count: int = None,
                         status: str = 'success', error_message: str = None):
        """添加查询历史"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO query_history (connection_name, sql_text, execution_time_ms, row_count, status, error_message)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (connection_name, sql_text, execution_time_ms, row_count, status, error_message))
            
            conn.commit()
        except Exception as e:
            print(f"添加查询历史失败: {e}")
        finally:
            conn.close()
    
    def get_query_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取查询历史"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM query_history 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        history = []
        for row in rows:
            history.append({
                'connection_name': row['connection_name'],
                'sql_text': row['sql_text'],
                'execution_time_ms': row['execution_time_ms'],
                'row_count': row['row_count'],
                'created_at': row['created_at']
            })
        
        conn.close()
        return history
    
    def clear_query_history(self) -> bool:
        """清空查询历史"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM query_history')
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"清空查询历史失败: {e}")
            return False
        finally:
            conn.close()
    
    # ==================== SQL 任务管理 ====================
    
    def save_sql_task(self, task_name: str, sql_content: str, 
                     description: str = None, connection_name: str = None) -> bool:
        """保存 SQL 任务"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            # 检查任务名是否已存在
            cursor.execute('SELECT id FROM sql_tasks WHERE task_name = ?', (task_name,))
            existing = cursor.fetchone()
            
            if existing:
                # 更新现有任务
                cursor.execute('''
                    UPDATE sql_tasks 
                    SET sql_content = ?, description = ?, connection_name = ?, 
                        updated_at = CURRENT_TIMESTAMP
                    WHERE task_name = ?
                ''', (sql_content, description, connection_name, task_name))
            else:
                # 新增任务
                cursor.execute('''
                    INSERT INTO sql_tasks (task_name, sql_content, description, connection_name)
                    VALUES (?, ?, ?, ?)
                ''', (task_name, sql_content, description, connection_name))
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"保存 SQL 任务失败: {e}")
            return False
        finally:
            conn.close()
    
    def get_all_sql_tasks(self) -> List[Dict[str, Any]]:
        """获取所有 SQL 任务"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM sql_tasks 
            ORDER BY updated_at DESC
        ''')
        
        rows = cursor.fetchall()
        tasks = []
        for row in rows:
            tasks.append({
                'id': row['id'],
                'task_name': row['task_name'],
                'sql_content': row['sql_content'],
                'description': row['description'],
                'connection_name': row['connection_name'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at']
            })
        
        conn.close()
        return tasks
    
    def get_sql_task(self, task_name: str) -> Optional[Dict[str, Any]]:
        """获取指定 SQL 任务"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM sql_tasks WHERE task_name = ?', (task_name,))
        row = cursor.fetchone()
        
        if row:
            result = {
                'id': row['id'],
                'task_name': row['task_name'],
                'sql_content': row['sql_content'],
                'description': row['description'],
                'connection_name': row['connection_name'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at']
            }
        else:
            result = None
        
        conn.close()
        return result
    
    def delete_sql_task(self, task_name: str) -> bool:
        """删除 SQL 任务"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM sql_tasks WHERE task_name = ?', (task_name,))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"删除 SQL 任务失败: {e}")
            return False
        finally:
            conn.close()

    def update_sql_task(self, task_id: int, task_name: str, sql_content: str,
                       description: str = None, connection_name: str = None) -> bool:
        """更新 SQL 任务"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()

        try:
            cursor.execute('''
                UPDATE sql_tasks
                SET task_name = ?, sql_content = ?, description = ?, connection_name = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (task_name, sql_content, description, connection_name, task_id))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"更新 SQL 任务失败: {e}")
            return False
        finally:
            conn.close()

    # ==================== 常用片段管理 ====================
    
    def get_all_snippets(self) -> List[Dict[str, Any]]:
        """获取所有常用片段"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM common_snippets 
            ORDER BY sort_order, id
        ''')
        
        rows = cursor.fetchall()
        snippets = []
        for row in rows:
            snippets.append({
                'id': row['id'],
                'snippet_name': row['snippet_name'],
                'snippet_content': row['snippet_content'],
                'description': row['description'],
                'category': row['category'],
                'sort_order': row['sort_order']
            })
        
        conn.close()
        return snippets
    
    def add_snippet(self, snippet_name: str, snippet_content: str, 
                   description: str = None, category: str = 'general') -> bool:
        """添加常用片段"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO common_snippets (snippet_name, snippet_content, description, category)
                VALUES (?, ?, ?, ?)
            ''', (snippet_name, snippet_content, description, category))
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"添加常用片段失败: {e}")
            return False
        finally:
            conn.close()
    
    def delete_snippet(self, snippet_id: int) -> bool:
        """删除常用片段"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()

        try:
            cursor.execute('DELETE FROM common_snippets WHERE id = ?', (snippet_id,))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"删除常用片段失败: {e}")
            return False
        finally:
            conn.close()

    def update_snippet(self, snippet_id: int, snippet_name: str, snippet_content: str,
                       description: str = None, category: str = 'general') -> bool:
        """更新常用片段"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()

        try:
            cursor.execute('''
                UPDATE common_snippets
                SET snippet_name = ?, snippet_content = ?, description = ?, category = ?
                WHERE id = ?
            ''', (snippet_name, snippet_content, description, category, snippet_id))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"更新常用片段失败: {e}")
            return False
        finally:
            conn.close()

    # ==================== 数据迁移 ====================
    
    def migrate_from_json(self, connections_json: str = None, ai_config_json: str = None):
        """从 JSON 文件迁移数据到 SQLite"""
        # 迁移连接配置
        if connections_json and Path(connections_json).exists():
            try:
                with open(connections_json, 'r', encoding='utf-8') as f:
                    connections = json.load(f)
                
                for name, config in connections.items():
                    self.save_connection(config)
                
                print(f"✓ 成功迁移 {len(connections)} 个连接配置")
            except Exception as e:
                print(f"迁移连接配置失败: {e}")
        
        # 迁移 AI 配置
        if ai_config_json and Path(ai_config_json).exists():
            try:
                with open(ai_config_json, 'r', encoding='utf-8') as f:
                    ai_config = json.load(f)
                
                self.save_ai_config(ai_config)
                print(f"✓ 成功迁移 AI 配置")
            except Exception as e:
                print(f"迁移 AI 配置失败: {e}")
