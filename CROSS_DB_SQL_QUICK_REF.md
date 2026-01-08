# 跨库 SQL 快速参考

## 📝 基本语法

```sql
连接名.表名
```

## ✅ 支持的所有 SQL 操作

### 1️⃣ SELECT（查询）

```sql
SELECT * FROM 127.tb1;
SELECT * FROM ee.无标题 WHERE age > 18;
SELECT COUNT(*) FROM 127.users;
```

### 2️⃣ INSERT（插入）

```sql
INSERT INTO 127.tb1 SELECT * FROM ee.无标题;
INSERT INTO ee.backup SELECT * FROM 127.orders WHERE date > '2024-01-01';
```

### 3️⃣ CREATE TABLE（建表）

```sql
-- 从其他连接创建表
CREATE TABLE 127.t1 AS SELECT * FROM ee.无标题;

-- 创建空表
CREATE TABLE 127.users (id INT, name VARCHAR(100));
```

### 4️⃣ UPDATE（更新）

```sql
UPDATE 127.users SET status = 'inactive' WHERE last_login < '2023-01-01';
UPDATE ee.products SET price = price * 1.1;
```

### 5️⃣ DELETE（删除数据）

```sql
DELETE FROM 127.temp_data WHERE created_at < '2024-01-01';
DELETE FROM ee.logs WHERE level = 'DEBUG';
```

### 6️⃣ DROP TABLE（删除表）

```sql
DROP TABLE 127.old_table;
DROP TABLE IF EXISTS ee.temp_table;
```

### 7️⃣ ALTER TABLE（修改表结构）

```sql
ALTER TABLE 127.users ADD COLUMN phone VARCHAR(20);
ALTER TABLE ee.products MODIFY COLUMN price DECIMAL(10,2);
```

### 8️⃣ TRUNCATE（清空表）

```sql
TRUNCATE TABLE 127.temp_data;
TRUNCATE TABLE ee.logs;
```

### 9️⃣ 其他操作

```sql
-- 创建索引
CREATE INDEX idx_name ON 127.users(name);

-- 删除索引
DROP INDEX idx_name ON 127.users;

-- 重命名表（部分数据库支持）
RENAME TABLE 127.old_name TO 127.new_name;
```

## 🚀 使用步骤

1. **配置连接**：新建至少 2 个连接
2. **激活连接**：双击连接名，显示 ✓
3. **编写 SQL**：使用 `连接名.表名` 格式
4. **执行查询**：按 F5 或点击"执行查询"

## 💡 示例

### 示例 1：跨库建表

```sql
-- 从 ee 连接的数据创建 127 连接的表
CREATE TABLE 127.t1 AS SELECT * FROM ee.无标题;
```

### 示例 2：跨库插入

```sql
-- 从 ee 插入到 127
INSERT INTO 127.tb1 SELECT * FROM ee.无标题;
```

### 示例 3：更新数据

```sql
-- 更新 127 连接的表
UPDATE 127.users SET status = 'active' WHERE id > 100;
```

### 示例 4：删除数据

```sql
-- 删除 ee 连接的旧数据
DELETE FROM ee.logs WHERE date < '2024-01-01';
```

### 示例 5：删除表

```sql
-- 删除 127 连接的临时表
DROP TABLE IF EXISTS 127.temp_table;
```

## ⚠️ 注意事项

1. **连接必须激活**：使用的连接必须显示 ✓ 标记
2. **单连接操作**：UPDATE、DELETE、DROP 等只能涉及一个连接
3. **跨库 JOIN**：暂不支持多连接的 JOIN 操作
4. **数据类型**：CREATE TABLE AS SELECT 会自动推断数据类型

## 🎯 状态栏提示

执行时状态栏会显示：
```
🔄 跨库查询 - 涉及 2 个连接: | • 127: t1 (✓ 已连接) | • ee: 无标题 (✓ 已连接)
```

## 📚 完整文档

详细说明请参考：`CROSS_DB_SQL_GUIDE.md`
