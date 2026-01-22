"""
SQL 导出工具 - 主入口
MySQL 查询结果导出为 INSERT SQL 语句

使用方法:
    python main.py
"""
import os
import sys
from pathlib import Path

# 必须在导入 cryptography 之前设置环境变量
os.environ['CRYPTOGRAPHY_OPENSSL_NO_LEGACY'] = '1'

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from gui.main_window import main

if __name__ == '__main__':
    main()
