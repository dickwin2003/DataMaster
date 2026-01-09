# 配置系统说明

## 📦 SQLite 元数据库

DataMaster 使用 SQLite 数据库存储所有配置信息，替代了之前的 JSON 文件方式。

### 数据库位置

```
config/metadata.db
```

### 优势

相比 JSON 文件，SQLite 配置系统提供：

- ✅ **事务安全**：原子性操作，避免配置损坏
- ✅ **查询能力**：支持 SQL 查询和过滤
- ✅ **扩展性**：易于添加新表和字段
- ✅ **历史记录**：支持查询历史等功能
- ✅ **并发安全**：多进程访问无冲突
- ✅ **数据完整性**：约束和索引保证数据质量

## 🗄️ 数据库表结构

### 1. connections（连接配置表）

存储所有数据库连接配置。

```sql
CREATE TABLE connections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,           -- 连接名称
    db_type TEXT NOT NULL,               -- 数据库类型（MySQL/StarRocks/SQLite/DuckDB）
    host TEXT,                           -- 主机地址
    port INTEGER,                        -- 端口号
    user TEXT,                           -- 用户名
    password TEXT,                       -- 密码
    database TEXT NOT NULL,              -- 数据库名/文件路径
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 2. ai_config（AI 配置表）

存储 AI SQL 生成器配置。

```sql
CREATE TABLE ai_config (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    api_url TEXT NOT NULL,               -- API 地址
    api_key TEXT NOT NULL,               -- API 密钥
    model TEXT NOT NULL,                 -- 模型名称
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 3. app_settings（应用设置表）

存储应用级别的设置（键值对）。

```sql
CREATE TABLE app_settings (
    key TEXT PRIMARY KEY,                -- 设置键
    value TEXT NOT NULL,                 -- 设置值
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 4. query_history（查询历史表）

存储 SQL 查询历史记录。

```sql
CREATE TABLE query_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connection_name TEXT,                -- 连接名称
    sql_text TEXT NOT NULL,              -- SQL 语句
    execution_time_ms INTEGER,           -- 执行时间（毫秒）
    row_count INTEGER,                   -- 结果行数
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## 🔧 ConfigManager API

### 连接配置管理

```python
from core.config_manager import ConfigManager

config_manager = ConfigManager()

# 获取所有连接
connections = config_manager.get_all_connections()

# 获取单个连接
connection = config_manager.get_connection('my_db')

# 保存连接（新增或更新）
config_manager.save_connection({
    'name': 'my_db',
    'db_type': 'MySQL',
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '123456',
    'database': 'test'
})

# 删除连接
config_manager.delete_connection('my_db')

# 重命名连接
config_manager.rename_connection('old_name', 'new_name')
```

### AI 配置管理

```python
# 获取 AI 配置
ai_config = config_manager.get_ai_config()

# 保存 AI 配置
config_manager.save_ai_config({
    'api_url': 'https://api.openai.com/v1/chat/completions',
    'api_key': 'sk-xxx',
    'model': 'gpt-4'
})
```

### 应用设置管理

```python
# 获取设置
theme = config_manager.get_setting('theme', 'light')

# 保存设置
config_manager.save_setting('theme', 'dark')
```

### 查询历史管理

```python
# 添加查询历史
config_manager.add_query_history(
    connection_name='my_db',
    sql_text='SELECT * FROM users',
    execution_time_ms=150,
    row_count=100
)

# 获取查询历史（最近 100 条）
history = config_manager.get_query_history(limit=100)

# 清空查询历史
config_manager.clear_query_history()
```

## 🔄 从 JSON 迁移到 SQLite

### 自动迁移

运行迁移脚本：

```bash
python migrate_config.py
```

脚本会：
1. 读取 `src/config/connections.json`
2. 读取 `src/config/ai_config.json`
3. 将数据导入到 `config/metadata.db`
4. 询问是否删除旧的 JSON 文件

### 手动迁移

```python
from core.config_manager import ConfigManager

config_manager = ConfigManager()

# 迁移配置
config_manager.migrate_from_json(
    connections_json='src/config/connections.json',
    ai_config_json='src/config/ai_config.json'
)
```

## 📊 数据库管理

### 查看数据库

使用任何 SQLite 客户端工具：

```bash
# 命令行
sqlite3 config/metadata.db

# 查看所有连接
SELECT * FROM connections;

# 查看 AI 配置
SELECT * FROM ai_config;

# 查看查询历史
SELECT * FROM query_history ORDER BY created_at DESC LIMIT 10;
```

### 备份数据库

```bash
# 备份
cp config/metadata.db config/metadata.db.backup

# 恢复
cp config/metadata.db.backup config/metadata.db
```

### 导出为 JSON（如需要）

```python
import json
from core.config_manager import ConfigManager

config_manager = ConfigManager()

# 导出连接配置
connections = config_manager.get_all_connections()
with open('connections_export.json', 'w', encoding='utf-8') as f:
    json.dump(connections, f, indent=2, ensure_ascii=False)
```

## 🔐 安全性

### 密码存储

- 当前版本：明文存储在数据库中
- 建议：数据库文件应设置适当的文件权限
- 未来改进：可以添加密码加密功能

### 文件权限

```bash
# Linux/Mac
chmod 600 config/metadata.db

# Windows
# 右键 → 属性 → 安全 → 编辑权限
```

## 🆕 新功能

### 查询历史

应用会自动记录所有执行的 SQL 查询，包括：
- 连接名称
- SQL 语句
- 执行时间
- 结果行数
- 执行时间戳

未来可以基于此实现：
- 查询历史浏览
- 常用查询收藏
- 查询性能分析

## 🔧 故障排除

### 数据库损坏

```bash
# 检查数据库完整性
sqlite3 config/metadata.db "PRAGMA integrity_check;"

# 如果损坏，从备份恢复
cp config/metadata.db.backup config/metadata.db
```

### 重置配置

```bash
# 删除数据库（将丢失所有配置）
rm config/metadata.db

# 重启应用，会自动创建新数据库
python main.py
```

### 迁移失败

如果迁移脚本失败：

1. 检查 JSON 文件格式是否正确
2. 手动检查数据库：`sqlite3 config/metadata.db`
3. 查看错误日志
4. 如需要，手动添加配置

## 📝 开发指南

### 添加新配置表

```python
# 在 ConfigManager.__init_database() 中添加
cursor.execute('''
    CREATE TABLE IF NOT EXISTS my_new_table (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT NOT NULL,
        value TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')
```

### 添加新配置方法

```python
def get_my_config(self, key: str) -> Optional[str]:
    """获取自定义配置"""
    conn = sqlite3.connect(self.db_path)
    cursor = conn.cursor()
    cursor.execute('SELECT value FROM my_new_table WHERE key = ?', (key,))
    row = cursor.fetchone()
    result = row[0] if row else None
    conn.close()
    return result
```

## 🎯 最佳实践

1. **定期备份**：定期备份 `config/metadata.db`
2. **版本控制**：不要将 `metadata.db` 提交到 Git（已在 .gitignore 中）
3. **迁移测试**：在生产环境迁移前先在测试环境验证
4. **错误处理**：所有数据库操作都应有异常处理
5. **事务使用**：批量操作使用事务提高性能

## 📚 相关文件

- `src/core/config_manager.py` - 配置管理器实现
- `migrate_config.py` - JSON 到 SQLite 迁移脚本
- `config/metadata.db` - SQLite 数据库文件（运行时生成）
- `.gitignore` - 已排除数据库文件

## 🔮 未来计划

- [ ] 密码加密存储
- [ ] 配置导入/导出功能
- [ ] 查询历史浏览界面
- [ ] 常用查询收藏功能
- [ ] 多用户配置支持
- [ ] 云端配置同步
