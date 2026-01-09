# DuckDB 使用指南

## 🦆 什么是 DuckDB？

DuckDB 是一个高性能的分析型数据库，特别适合：
- 📊 快速分析 Excel、CSV、Parquet 文件
- 💾 处理大数据集（GB 级别）
- ⚡ 极快的查询速度（比传统数据库快 10-100 倍）
- 🔄 无需导入，直接查询文件

## 📋 使用步骤

### 1. 创建 DuckDB 连接

**方法一：内存数据库（推荐用于临时分析）**
```
新建连接 → 选择 DuckDB
数据库路径: :memory:
保存
```

**方法二：持久化数据库（保存数据）**
```
新建连接 → 选择 DuckDB
数据库路径: E:/data/my_database.duckdb
保存
```

### 2. 连接到 DuckDB

双击左侧的 DuckDB 连接名称，看到绿色 "✓ 已连接" 提示即成功。

### 3. 加载文件

**方式一：使用"加载文件"按钮（推荐）**
1. 连接成功后，点击工具栏 "📁 加载文件"
2. 选择文件（Excel/CSV/Parquet）
3. 输入表名（或使用默认名称）
4. 点击确定

**方式二：直接用 SQL 查询文件**
```sql
-- 查询 CSV 文件（无需预加载）
SELECT * FROM read_csv_auto('E:/data/flight_journey.csv');

-- 查询 Excel 文件
SELECT * FROM 'E:/data/sales_report.xlsx';

-- 查询 Parquet 文件
SELECT * FROM read_parquet('E:/data/data.parquet');
```

### 4. 查看已加载的表

连接成功后，左侧会显示：
```
✓ duckdb
  └─ 📊 表
      ├─ flight_journey
      ├─ sales_report
      └─ ...
```

**展开 "📊 表" 节点**即可看到所有表。

### 5. 查询数据

**方法一：双击表名**
- 双击左侧的表名
- 自动生成查询：`SELECT * FROM table_name LIMIT 100;`
- 按 F5 或点击 "执行查询" 查看结果

**方法二：手动编写 SQL**
```sql
-- 基础查询
SELECT * FROM flight_journey LIMIT 100;

-- 条件筛选
SELECT * FROM flight_journey WHERE age > 30;

-- 聚合统计
SELECT 
    destination, 
    COUNT(*) as count,
    AVG(age) as avg_age
FROM flight_journey
GROUP BY destination;

-- 多表关联
SELECT a.*, b.name
FROM flight_journey a
JOIN customer_info b ON a.customer_id = b.id;
```

## 🎯 常见使用场景

### 场景 1：快速分析 Excel 报表

```sql
-- 1. 加载 Excel 文件（使用"加载文件"按钮）
-- 2. 查询数据
SELECT * FROM sales_report WHERE sales_amount > 10000;

-- 3. 统计分析
SELECT 
    region,
    SUM(sales_amount) as total_sales,
    COUNT(*) as order_count
FROM sales_report
GROUP BY region
ORDER BY total_sales DESC;
```

### 场景 2：合并多个 CSV 文件

```sql
-- 方法一：加载后合并
SELECT * FROM file1
UNION ALL
SELECT * FROM file2
UNION ALL
SELECT * FROM file3;

-- 方法二：直接查询文件
SELECT * FROM read_csv_auto('E:/data/*.csv');
```

### 场景 3：数据清洗和转换

```sql
-- 数据清洗
SELECT 
    TRIM(name) as name,
    CAST(age AS INTEGER) as age,
    LOWER(email) as email,
    CASE 
        WHEN status = '' THEN 'unknown'
        ELSE status
    END as status
FROM customer_data
WHERE age IS NOT NULL;

-- 导出为新表
CREATE TABLE cleaned_data AS
SELECT * FROM customer_data WHERE ...;
```

### 场景 4：大数据分析

```sql
-- DuckDB 可以轻松处理 GB 级别的数据
SELECT 
    DATE_TRUNC('month', order_date) as month,
    SUM(amount) as total_amount
FROM large_orders
GROUP BY month
ORDER BY month;
```

## 💡 高级技巧

### 1. 直接查询文件（无需加载）

```sql
-- CSV
SELECT * FROM 'E:/data/file.csv';

-- Excel
SELECT * FROM 'E:/data/file.xlsx';

-- Parquet
SELECT * FROM 'E:/data/file.parquet';

-- 通配符（多文件）
SELECT * FROM 'E:/data/*.csv';
```

### 2. 创建视图

```sql
CREATE VIEW high_value_customers AS
SELECT * FROM customers WHERE total_spend > 10000;

-- 查询视图
SELECT * FROM high_value_customers;
```

### 3. 导出数据

```sql
-- 导出为 CSV
COPY (SELECT * FROM my_table) TO 'E:/output/result.csv' (HEADER, DELIMITER ',');

-- 导出为 Parquet
COPY (SELECT * FROM my_table) TO 'E:/output/result.parquet' (FORMAT PARQUET);
```

### 4. 性能优化

```sql
-- 使用 LIMIT 限制结果
SELECT * FROM large_table LIMIT 1000;

-- 使用索引（DuckDB 自动优化）
SELECT * FROM table WHERE id = 123;

-- 使用 EXPLAIN 查看执行计划
EXPLAIN SELECT * FROM table WHERE ...;
```

## ⚠️ 常见问题

### Q1: 为什么看不到表？

**解决方案：**
1. 确保已连接到 DuckDB（顶部显示绿色 "✓ 已连接"）
2. 展开左侧 "📊 表" 节点
3. 如果还是看不到，尝试刷新连接

### Q2: Excel 文件加载失败？

**解决方案：**
```bash
# 确保安装了依赖
pip install pandas openpyxl
```

### Q3: 中文文件名或路径问题？

**解决方案：**
- 使用绝对路径
- 路径中使用正斜杠 `/` 而不是反斜杠 `\`
- 或者使用 "加载文件" 按钮，自动处理路径

### Q4: 如何保存查询结果？

**方法一：导出为 SQL**
- 点击结果标签页的 "导出此结果集"
- 生成 INSERT 语句

**方法二：导出为文件**
```sql
COPY (SELECT * FROM my_table) TO 'E:/output/result.csv';
```

## 📊 性能对比

| 操作 | Excel 打开 | DuckDB 查询 | 提升 |
|------|-----------|------------|------|
| 10MB 文件 | 5-10s | 0.5s | 10-20x |
| 100MB 文件 | 30-60s | 2-3s | 10-20x |
| 1GB 文件 | 无法打开 | 10-15s | ∞ |

## 🎓 学习资源

- DuckDB 官方文档: https://duckdb.org/docs/
- SQL 教程: https://www.w3schools.com/sql/
- 数据分析最佳实践: 使用 DuckDB 替代 Excel 进行大数据分析

## 🚀 快速开始示例

```sql
-- 1. 加载 CSV 文件
-- 使用 "📁 加载文件" 按钮加载 flight_journey.csv

-- 2. 查看数据
SELECT * FROM flight_journey LIMIT 10;

-- 3. 统计分析
SELECT 
    destination,
    COUNT(*) as passenger_count,
    AVG(age) as avg_age
FROM flight_journey
GROUP BY destination
ORDER BY passenger_count DESC;

-- 4. 筛选数据
SELECT * FROM flight_journey 
WHERE age BETWEEN 25 AND 35
  AND destination = 'Beijing';

-- 5. 导出结果
COPY (
    SELECT * FROM flight_journey WHERE age > 30
) TO 'E:/output/filtered_data.csv' (HEADER);
```

现在您可以像使用 DBeaver 一样使用 DataMaster 分析数据了！
