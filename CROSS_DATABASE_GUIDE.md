# 跨库操作指南

## 🔄 什么是跨库操作？

跨库操作允许您在不同的数据库之间传输数据，支持异构数据库之间的数据迁移和同步。

**支持的场景**：
- MySQL → DuckDB（将生产数据导入分析库）
- DuckDB → MySQL（将分析结果写回生产库）
- MySQL → StarRocks（数据仓库同步）
- SQLite → MySQL（本地数据上传）
- 任意数据库组合

## 📋 使用步骤

### 1. 配置多个数据库连接

首先需要配置至少 2 个数据库连接：

```
工具栏 → 新建连接
```

**示例配置**：

**源数据库（MySQL）**：
- 名称：`production_db`
- 类型：MySQL
- 主机：`localhost`
- 端口：`3306`
- 数据库：`sales`

**目标数据库（DuckDB）**：
- 名称：`analytics_db`
- 类型：DuckDB
- 数据库：`:memory:` 或 `E:/data/analytics.duckdb`

### 2. 同时连接多个数据库

DataMaster 支持同时连接多个数据库：

1. 双击左侧的 `production_db` → 连接成功（显示 ✓）
2. 双击左侧的 `analytics_db` → 连接成功（显示 ✓）

**状态栏会显示**：`✓ 已连接: analytics_db (共 2 个活动连接)`

### 3. 打开跨库传输对话框

```
工具栏 → 🔄 跨库传输
```

### 4. 配置传输参数

**源数据库**：
- 选择源连接：`production_db`
- 状态：✓ 已连接

**源查询 SQL**：
```sql
SELECT * FROM users WHERE created_at > '2024-01-01'
```

**目标数据库**：
- 选择目标连接：`analytics_db`
- 状态：✓ 已连接
- 目标表名：`users_2024`

**传输选项**：
- ✅ 自动创建目标表
- 批次大小：1000 行/批次

### 5. 开始传输

点击 **"开始传输"** 按钮，系统会：

1. ✅ 从源数据库查询数据
2. ✅ 获取列信息和数据类型
3. ✅ 在目标数据库创建表（如果选择）
4. ✅ 批量插入数据
5. ✅ 显示传输进度

**传输完成后显示**：
```
成功传输 15,234 行数据到表 users_2024
```

## 🎯 常见使用场景

### 场景 1：MySQL → DuckDB（数据分析）

**目的**：将生产数据导入 DuckDB 进行快速分析

```sql
-- 源 SQL（MySQL）
SELECT 
    order_id,
    customer_id,
    order_date,
    total_amount,
    status
FROM orders
WHERE order_date >= '2024-01-01'
```

**配置**：
- 源：`production_mysql`
- 目标：`analytics_duckdb`
- 目标表：`orders_2024`
- 自动创建表：✅

**优势**：
- DuckDB 分析速度快 10-100 倍
- 不影响生产数据库性能
- 支持复杂的分析查询

### 场景 2：DuckDB → MySQL（结果回写）

**目的**：将分析结果写回生产数据库

```sql
-- 源 SQL（DuckDB）
SELECT 
    customer_id,
    SUM(total_amount) as total_spent,
    COUNT(*) as order_count,
    AVG(total_amount) as avg_order_value
FROM orders_2024
GROUP BY customer_id
HAVING total_spent > 10000
```

**配置**：
- 源：`analytics_duckdb`
- 目标：`production_mysql`
- 目标表：`high_value_customers`
- 自动创建表：✅

### 场景 3：Excel → MySQL（数据导入）

**步骤**：

1. 连接 DuckDB（内存模式）
2. 加载 Excel 文件到 DuckDB
   ```
   工具栏 → 📁 加载文件 → 选择 Excel
   ```
3. 连接 MySQL
4. 跨库传输
   ```sql
   SELECT * FROM excel_data
   ```

### 场景 4：MySQL → StarRocks（数据仓库）

**目的**：将业务数据同步到数据仓库

```sql
-- 源 SQL（MySQL）
SELECT * FROM fact_sales
WHERE date = CURDATE()
```

**配置**：
- 源：`mysql_prod`
- 目标：`starrocks_dw`
- 目标表：`fact_sales`
- 自动创建表：❌（表已存在）

### 场景 5：数据库迁移

**目的**：从 SQLite 迁移到 MySQL

```sql
-- 源 SQL（SQLite）
SELECT * FROM users
```

**配置**：
- 源：`sqlite_local`
- 目标：`mysql_cloud`
- 目标表：`users`
- 批次大小：5000

## ⚙️ 高级配置

### 批次大小

**作用**：控制每次插入的行数

- **小批次（100-500）**：
  - 适合网络不稳定
  - 减少内存占用
  - 更频繁的进度更新

- **大批次（5000-10000）**：
  - 传输速度更快
  - 减少网络往返
  - 适合本地传输

**推荐值**：
- 本地数据库：5000-10000
- 远程数据库：1000-2000
- 大数据量：2000-5000

### 自动创建表

**启用时**：
- 自动分析源数据类型
- 在目标数据库创建表
- 自动映射数据类型

**禁用时**：
- 目标表必须已存在
- 列名和类型必须匹配
- 适合追加数据

### 数据类型映射

系统会自动映射数据类型：

| 源类型 | MySQL/StarRocks | DuckDB | SQLite |
|--------|----------------|--------|--------|
| INTEGER | INT | INTEGER | INTEGER |
| VARCHAR | VARCHAR(255) | VARCHAR | TEXT |
| TEXT | TEXT | VARCHAR | TEXT |
| DATETIME | DATETIME | TIMESTAMP | TEXT |
| DATE | DATE | DATE | TEXT |
| DECIMAL | DECIMAL | DECIMAL | REAL |

## 💡 最佳实践

### 1. 先测试小数据量

```sql
-- 使用 LIMIT 先测试
SELECT * FROM large_table LIMIT 100
```

### 2. 使用条件过滤

```sql
-- 只传输需要的数据
SELECT * FROM orders 
WHERE status = 'completed' 
  AND order_date >= '2024-01-01'
```

### 3. 选择必要的列

```sql
-- 不要使用 SELECT *
SELECT 
    id,
    name,
    email,
    created_at
FROM users
```

### 4. 监控传输进度

传输过程中会显示：
- ✅ 当前进度百分比
- ✅ 已传输行数
- ✅ 当前操作状态

### 5. 错误处理

如果传输失败：
1. 检查两个数据库都已连接
2. 验证 SQL 语句正确
3. 确认目标表名有效
4. 检查网络连接
5. 查看错误信息

## ⚠️ 注意事项

### 1. 数据一致性

- 传输过程中源数据可能变化
- 建议在低峰期进行大数据量传输
- 考虑使用事务（如果支持）

### 2. 性能影响

- 大数据量传输会占用网络带宽
- 可能影响源数据库性能
- 建议使用只读副本作为源

### 3. 数据类型

- 某些类型可能无法完美映射
- 建议先测试小数据量
- 必要时手动创建目标表

### 4. 权限要求

**源数据库**：
- SELECT 权限

**目标数据库**：
- CREATE TABLE 权限（如果自动创建）
- INSERT 权限

### 5. 内存使用

- 批次大小影响内存占用
- 大批次 = 更多内存
- 根据系统资源调整

## 🔧 故障排除

### 问题 1：连接未显示

**症状**：下拉列表中没有连接

**解决**：
1. 检查是否已配置连接
2. 工具栏 → 新建连接

### 问题 2：状态显示"未连接"

**症状**：连接列表中显示"✗ 未连接"

**解决**：
1. 双击左侧连接名称
2. 等待连接成功（显示 ✓）
3. 再打开跨库传输

### 问题 3：传输失败

**症状**：显示"传输失败"错误

**可能原因**：
- SQL 语句错误
- 目标表已存在（且未禁用自动创建）
- 数据类型不兼容
- 权限不足
- 网络中断

**解决**：
1. 检查 SQL 语句
2. 查看详细错误信息
3. 手动创建目标表
4. 检查数据库权限

### 问题 4：传输很慢

**解决**：
1. 增加批次大小
2. 使用条件过滤减少数据量
3. 检查网络连接
4. 考虑在数据库服务器本地执行

## 📊 性能参考

| 数据量 | 批次大小 | 预计时间 | 内存占用 |
|--------|----------|----------|----------|
| 1,000 行 | 1000 | < 1 秒 | < 10 MB |
| 10,000 行 | 2000 | 2-5 秒 | 20-50 MB |
| 100,000 行 | 5000 | 20-60 秒 | 50-100 MB |
| 1,000,000 行 | 5000 | 5-10 分钟 | 100-200 MB |

*注：实际性能取决于网络速度、数据库性能和数据复杂度*

## 🎓 示例脚本

### 示例 1：每日数据同步

```sql
-- 从 MySQL 同步今天的订单到 DuckDB 分析
SELECT * FROM orders 
WHERE DATE(created_at) = CURDATE()
```

### 示例 2：数据聚合回写

```sql
-- 从 DuckDB 聚合结果写回 MySQL
SELECT 
    DATE(order_date) as date,
    COUNT(*) as order_count,
    SUM(total_amount) as total_revenue
FROM orders
GROUP BY DATE(order_date)
```

### 示例 3：数据清洗

```sql
-- 清洗后的数据传输
SELECT 
    TRIM(name) as name,
    LOWER(email) as email,
    CAST(age AS INTEGER) as age
FROM users
WHERE email IS NOT NULL
  AND age > 0
```

## 🚀 快速开始

1. **配置连接**：至少 2 个数据库
2. **连接数据库**：双击连接名称
3. **打开传输**：工具栏 → 🔄 跨库传输
4. **配置参数**：选择源/目标，输入 SQL
5. **开始传输**：点击"开始传输"

现在您可以轻松在不同数据库之间传输数据了！
