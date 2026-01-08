# SQL 跨库查询指南

## 🎯 功能说明

在 SQL 编辑器中直接使用**连接名称作为数据库前缀**来执行跨库查询，无需打开跨库传输对话框。

## 📝 语法格式

```sql
连接名.表名
```

**示例**：
- `127.tb1` - 连接名为 "127"，表名为 "tb1"
- `ee.无标题` - 连接名为 "ee"，表名为 "无标题"
- `production.users` - 连接名为 "production"，表名为 "users"

## 🚀 快速开始

### 1. 配置并连接多个数据库

```
1. 新建连接 → 名称: 127, 类型: MySQL
2. 新建连接 → 名称: ee, 类型: DuckDB
3. 双击 "127" → ✓ 已连接
4. 双击 "ee" → ✓ 已连接
```

### 2. 在 SQL 编辑器中使用跨库查询

**查询示例**：
```sql
-- 从连接 127 的 tb1 表查询
SELECT * FROM 127.tb1;

-- 从连接 ee 的无标题表查询
SELECT * FROM ee.无标题;
```

**跨库插入示例**：
```sql
-- 从连接 ee 查询数据，插入到连接 127
INSERT INTO 127.tb1 SELECT * FROM ee.无标题;
```

### 3. 执行查询

点击 **"执行查询 (F5)"** 或按 **F5** 键。

系统会：
1. ✅ 自动检测跨库引用
2. ✅ 验证连接是否已激活
3. ✅ 执行跨库查询
4. ✅ 显示结果

## 📋 支持的操作

### ✅ SELECT 查询

**单表查询**：
```sql
SELECT * FROM 127.tb1;
```

**带条件查询**：
```sql
SELECT * FROM 127.tb1 WHERE age > 18;
```

**聚合查询**：
```sql
SELECT 
    category,
    COUNT(*) as count,
    AVG(price) as avg_price
FROM ee.products
GROUP BY category;
```

**排序和限制**：
```sql
SELECT * FROM 127.users 
ORDER BY created_at DESC 
LIMIT 100;
```

### ✅ INSERT ... SELECT

**基本插入**：
```sql
INSERT INTO 127.tb1 SELECT * FROM ee.无标题;
```

**带条件插入**：
```sql
INSERT INTO 127.users 
SELECT * FROM ee.temp_users 
WHERE status = 'active';
```

**指定列插入**：
```sql
INSERT INTO 127.orders (id, user_id, amount)
SELECT order_id, customer_id, total 
FROM ee.sales_data;
```

### ✅ CREATE TABLE ... AS SELECT

**从其他连接创建表**：
```sql
CREATE TABLE 127.t1 AS SELECT * FROM ee.无标题;
```

**创建表并筛选数据**：
```sql
CREATE TABLE 127.active_users AS 
SELECT * FROM ee.users WHERE status = 'active';
```

**创建聚合表**：
```sql
CREATE TABLE 127.sales_summary AS
SELECT 
    DATE(order_date) as date,
    SUM(amount) as total_sales
FROM ee.orders
GROUP BY DATE(order_date);
```

### ✅ UPDATE

**更新表数据**：
```sql
UPDATE 127.users SET status = 'inactive' WHERE last_login < '2023-01-01';
```

**批量更新**：
```sql
UPDATE ee.products SET price = price * 1.1 WHERE category = 'electronics';
```

### ✅ DELETE

**删除数据**：
```sql
DELETE FROM 127.temp_data WHERE created_at < '2024-01-01';
```

**条件删除**：
```sql
DELETE FROM ee.logs WHERE level = 'DEBUG' AND date < CURDATE() - INTERVAL 30 DAY;
```

### ✅ DROP TABLE

**删除表**：
```sql
DROP TABLE 127.old_table;
```

**安全删除**：
```sql
DROP TABLE IF EXISTS ee.temp_table;
```

### ✅ ALTER TABLE

**添加列**：
```sql
ALTER TABLE 127.users ADD COLUMN phone VARCHAR(20);
```

**修改列**：
```sql
ALTER TABLE ee.products MODIFY COLUMN price DECIMAL(10,2);
```

### ✅ TRUNCATE TABLE

**清空表数据**：
```sql
TRUNCATE TABLE 127.temp_data;
```

### ✅ 其他 SQL 操作

系统支持任何有效的 SQL 语句，只要使用连接名.表名的格式：

```sql
-- 创建索引
CREATE INDEX idx_name ON 127.users(name);

-- 重命名表
RENAME TABLE 127.old_name TO 127.new_name;

-- 等等...
```

## 🎯 典型使用场景

### 场景 1：从 DuckDB 查询分析数据

```sql
-- 连接配置
-- 127: MySQL 生产库
-- analytics: DuckDB 分析库

-- 从 DuckDB 查询分析结果
SELECT 
    customer_id,
    total_spent,
    order_count
FROM analytics.customer_summary
WHERE total_spent > 10000;
```

### 场景 2：将数据从 MySQL 导入 DuckDB

```sql
-- 连接配置
-- mysql_prod: MySQL 生产库
-- duckdb_local: DuckDB 本地库

-- 导入数据到 DuckDB 进行分析
INSERT INTO duckdb_local.orders_2024
SELECT * FROM mysql_prod.orders
WHERE YEAR(order_date) = 2024;
```

### 场景 3：数据清洗后回写

```sql
-- 连接配置
-- source: 源数据库
-- target: 目标数据库

-- 清洗数据并插入
INSERT INTO target.clean_users
SELECT 
    TRIM(name) as name,
    LOWER(email) as email,
    age
FROM source.raw_users
WHERE email IS NOT NULL 
  AND age > 0;
```

### 场景 4：跨库数据对比

```sql
-- 从不同数据库查询数据进行对比

-- 查询生产库数据
SELECT COUNT(*) as prod_count FROM prod.orders;

-- 查询备份库数据
SELECT COUNT(*) as backup_count FROM backup.orders;
```

## ⚙️ 工作原理

### 1. 自动检测

系统会自动检测 SQL 中的跨库引用：

```sql
SELECT * FROM 127.tb1
              ↑
              检测到: 连接名 "127"
```

### 2. 连接验证

检查引用的连接是否已激活：
- ✅ 已连接 → 继续执行
- ❌ 未连接 → 提示错误

### 3. SQL 重写

将跨库 SQL 重写为目标数据库的本地 SQL：

**原始 SQL**：
```sql
SELECT * FROM 127.tb1
```

**重写后**（在连接 127 执行）：
```sql
SELECT * FROM tb1
```

### 4. 执行查询

在对应的数据库连接上执行重写后的 SQL。

## 🔍 状态栏提示

执行跨库查询时，状态栏会显示详细信息：

```
🔄 跨库查询 - 涉及 2 个连接: | • 127: tb1 (✓ 已连接) | • ee: 无标题 (✓ 已连接)
```

## ⚠️ 限制和注意事项

### 1. 连接必须已激活

**错误示例**：
```sql
SELECT * FROM 127.tb1
```
如果连接 "127" 未激活，会提示：
```
连接 '127' 未激活，请先连接该数据库
```

**解决方案**：
双击左侧的连接名称，确保显示 ✓ 标记。

### 2. 单连接查询

当前版本仅支持单个连接的查询：

**✅ 支持**：
```sql
-- 只涉及连接 127
SELECT * FROM 127.tb1 WHERE id > 100;
```

**❌ 不支持**：
```sql
-- 涉及多个连接的 JOIN
SELECT a.*, b.name 
FROM 127.orders a
JOIN ee.customers b ON a.customer_id = b.id;
```

**替代方案**：使用跨库传输功能先将数据导入同一数据库。

### 3. INSERT ... SELECT 限制

**✅ 支持**：
```sql
-- 从一个连接插入到另一个连接
INSERT INTO 127.tb1 SELECT * FROM ee.无标题;
```

**❌ 不支持**：
```sql
-- SELECT 中涉及多个连接
INSERT INTO 127.tb1 
SELECT a.*, b.name 
FROM ee.table1 a 
JOIN duckdb.table2 b ON a.id = b.id;
```

### 4. 连接名命名规则

连接名应该：
- ✅ 使用字母、数字、下划线、中文
- ✅ 简短易记（如：127, ee, prod, backup）
- ❌ 避免使用 SQL 关键字（如：select, from, where）
- ❌ 避免使用特殊字符（如：@, #, $）

## 💡 最佳实践

### 1. 使用有意义的连接名

**推荐**：
```
production → 生产库
analytics → 分析库
backup → 备份库
local → 本地库
```

**不推荐**：
```
db1, db2, db3 → 难以区分
```

### 2. 先测试小数据量

```sql
-- 先用 LIMIT 测试
SELECT * FROM 127.tb1 LIMIT 10;

-- 确认无误后再执行完整查询
SELECT * FROM 127.tb1;
```

### 3. 使用条件过滤

```sql
-- 只传输需要的数据
INSERT INTO target.users
SELECT * FROM source.users
WHERE created_at >= '2024-01-01';
```

### 4. 查看连接状态

在执行跨库查询前，确认：
- 左侧连接显示 ✓ 标记
- 状态栏显示活动连接数

### 5. 处理错误

如果查询失败：
1. 检查连接名是否正确
2. 确认连接已激活
3. 验证表名是否存在
4. 查看错误提示信息

## 🔧 故障排除

### 问题 1：提示"未检测到跨库引用"

**原因**：连接名不在活动连接列表中

**解决**：
1. 检查连接名拼写
2. 确认连接已配置
3. 双击连接名激活

### 问题 2：提示"连接未激活"

**原因**：引用的连接未连接

**解决**：
双击左侧的连接名称，等待显示 ✓

### 问题 3：查询失败

**可能原因**：
- 表名不存在
- 列名错误
- 数据类型不兼容
- 权限不足

**解决**：
1. 展开连接查看表列表
2. 双击表名自动插入
3. 检查 SQL 语法
4. 查看详细错误信息

### 问题 4：INSERT 失败

**可能原因**：
- 目标表不存在
- 列数不匹配
- 数据类型不兼容

**解决**：
1. 先创建目标表
2. 指定列名：`INSERT INTO table (col1, col2) SELECT ...`
3. 使用跨库传输的"自动创建表"功能

## 📊 性能建议

### 1. 使用索引

确保源表有适当的索引：
```sql
-- 在源数据库创建索引
CREATE INDEX idx_date ON orders(order_date);

-- 然后执行跨库查询
SELECT * FROM source.orders WHERE order_date > '2024-01-01';
```

### 2. 限制结果集

```sql
-- 使用 WHERE 条件
SELECT * FROM 127.tb1 WHERE status = 'active';

-- 使用 LIMIT
SELECT * FROM 127.tb1 LIMIT 1000;
```

### 3. 分批处理

对于大数据量，分批插入：
```sql
-- 按日期分批
INSERT INTO target.orders
SELECT * FROM source.orders
WHERE order_date = '2024-01-01';

INSERT INTO target.orders
SELECT * FROM source.orders
WHERE order_date = '2024-01-02';
```

## 🆚 对比：SQL 跨库 vs 跨库传输

| 特性 | SQL 跨库查询 | 跨库传输对话框 |
|------|------------|--------------|
| 使用方式 | SQL 编辑器 | 图形界面 |
| 灵活性 | 高（任意 SQL） | 中（固定流程） |
| 复杂查询 | 支持 | 不支持 |
| 自动建表 | 不支持 | 支持 |
| 进度显示 | 无 | 有 |
| 批量控制 | 无 | 有 |
| 适用场景 | 快速查询、简单插入 | 大数据量传输 |

**选择建议**：
- **SQL 跨库查询**：快速查询、临时操作、复杂 SQL
- **跨库传输**：大数据量、需要进度跟踪、自动建表

## 🎓 示例集合

### 示例 1：数据统计

```sql
-- 统计各连接的数据量
SELECT COUNT(*) as count FROM prod.orders;
SELECT COUNT(*) as count FROM backup.orders;
SELECT COUNT(*) as count FROM analytics.orders;
```

### 示例 2：数据同步

```sql
-- 同步今天的数据
INSERT INTO backup.orders
SELECT * FROM prod.orders
WHERE DATE(created_at) = CURDATE();
```

### 示例 3：数据清洗

```sql
-- 清洗并导入
INSERT INTO clean.users (id, name, email)
SELECT 
    id,
    TRIM(UPPER(name)) as name,
    LOWER(email) as email
FROM raw.users
WHERE email LIKE '%@%.%';
```

### 示例 4：数据验证

```sql
-- 验证数据一致性
SELECT 'prod' as source, COUNT(*) as count FROM prod.orders
UNION ALL
SELECT 'backup' as source, COUNT(*) as count FROM backup.orders;
```

## 🚀 快速参考

**基本语法**：
```sql
SELECT * FROM 连接名.表名;
INSERT INTO 连接名.表名 SELECT * FROM 连接名.表名;
```

**前提条件**：
1. 配置多个连接
2. 双击连接激活（显示 ✓）
3. 使用连接名作为前缀

**执行方式**：
- 点击"执行查询"按钮
- 按 F5 键

**查看状态**：
- 状态栏显示跨库信息
- 左侧连接显示 ✓ 标记

现在您可以在 SQL 编辑器中直接使用跨库查询了！
