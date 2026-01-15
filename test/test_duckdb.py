"""
测试 DuckDB 连接器功能
"""
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from core.db_connector_duckdb import DuckDBConnector

def test_duckdb_connection():
    """测试 DuckDB 连接"""
    print("=" * 60)
    print("测试 1: DuckDB 内存数据库连接")
    print("=" * 60)
    
    connector = DuckDBConnector(":memory:")
    success, msg = connector.connect()
    print(f"连接结果: {success}")
    print(f"消息: {msg}")
    
    if success:
        # 测试查询
        cursor = connector.get_connection().cursor()
        cursor.execute("SELECT 1 as test")
        result = cursor.fetchone()
        print(f"测试查询结果: {result}")
        
        # 测试 SHOW TABLES
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print(f"当前表数量: {len(tables)}")
        
        cursor.close()
    
    connector.disconnect()
    print()

def test_excel_loading():
    """测试 Excel 文件加载"""
    print("=" * 60)
    print("测试 2: Excel 文件加载")
    print("=" * 60)
    
    # 查找测试用的 Excel 文件
    test_file = "E:/project/data_analysis_flight/sales_analysis_report_20251114_110257.xlsx"
    
    if not Path(test_file).exists():
        print(f"警告: 测试文件不存在: {test_file}")
        print("跳过 Excel 加载测试")
        return
    
    connector = DuckDBConnector(":memory:")
    success, msg = connector.connect()
    
    if success:
        print(f"开始加载 Excel 文件: {test_file}")
        success, msg = connector.load_excel(test_file)
        print(f"加载结果: {success}")
        print(f"消息: {msg}")
        
        if success:
            # 查看加载的表
            cursor = connector.get_connection().cursor()
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            print(f"\n加载后的表:")
            for table in tables:
                print(f"  - {table[0]}")
                
                # 查看表结构
                cursor.execute(f"DESCRIBE {table[0]}")
                columns = cursor.fetchall()
                print(f"    列数: {len(columns)}")
                
                # 查看数据行数
                cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
                count = cursor.fetchone()[0]
                print(f"    行数: {count}")
            
            cursor.close()
    
    connector.disconnect()
    print()

def test_csv_loading():
    """测试 CSV 文件加载"""
    print("=" * 60)
    print("测试 3: CSV 文件加载")
    print("=" * 60)
    
    # 创建一个测试 CSV 文件
    test_csv = Path("test_data.csv")
    test_csv.write_text("id,name,age\n1,张三,25\n2,李四,30\n3,王五,28\n", encoding='utf-8')
    
    connector = DuckDBConnector(":memory:")
    success, msg = connector.connect()
    
    if success:
        print(f"开始加载 CSV 文件: {test_csv}")
        success, msg = connector.load_csv(str(test_csv))
        print(f"加载结果: {success}")
        print(f"消息: {msg}")
        
        if success:
            # 查询数据
            cursor = connector.get_connection().cursor()
            cursor.execute("SELECT * FROM test_data")
            rows = cursor.fetchall()
            print(f"\n查询结果:")
            for row in rows:
                print(f"  {row}")
            cursor.close()
    
    connector.disconnect()
    
    # 清理测试文件
    if test_csv.exists():
        test_csv.unlink()
    print()

def test_table_name_validation():
    """测试表名验证"""
    print("=" * 60)
    print("测试 4: 表名验证")
    print("=" * 60)
    
    import re
    
    test_names = [
        "sales_analysis_report_20251114_110257",
        "123_test",
        "test-name-with-dashes",
        "test name with spaces",
        "测试中文名称",
    ]
    
    for name in test_names:
        # 应用表名验证逻辑
        table_name = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        if not table_name or table_name[0].isdigit():
            table_name = 't_' + table_name
        
        print(f"原始名称: {name:40} -> 表名: {table_name}")
    print()

if __name__ == "__main__":
    try:
        test_duckdb_connection()
        test_table_name_validation()
        test_csv_loading()
        test_excel_loading()
        
        print("=" * 60)
        print("所有测试完成!")
        print("=" * 60)
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
