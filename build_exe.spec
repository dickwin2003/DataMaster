# -*- mode: python ; coding: utf-8 -*-
"""
DataMaster PyInstaller 配置文件
使用方法: pyinstaller build_exe.spec
"""
import os
import sys

# Remove Git from PATH to avoid OpenSSL conflicts
new_path = [p for p in os.environ.get('PATH', '').split(os.pathsep) if 'Git' not in p]
os.environ['PATH'] = os.pathsep.join(new_path)

# Set OpenSSL environment variable
os.environ['CRYPTOGRAPHY_OPENSSL_NO_LEGACY'] = '1'

block_cipher = None

# 排除不需要的模块，减小文件大小并加快编译速度
excludes = [
    # AI/ML 框架（项目不需要）
    'torch', 'torchvision', 'torchaudio',
    'tensorflow', 'keras',
    'sklearn', 'scikit-learn',
    'transformers', 'datasets',
    'fastai', 'timm',
    'spacy', 'thinc', 'srsly',
    'jieba', 'sudachipy',
    'lightgbm', 'xgboost', 'catboost',
    'cv2', 'PIL.Image', 'PIL.ImageFilter',
    # Web 相关（项目不需要）
    'selenium', 'playwright',
    'flask', 'django', 'fastapi', 'uvicorn',
    'bokeh', 'plotly', 'altair',
    'requests_html',
    # 数据可视化（项目不需要）
    'matplotlib', 'seaborn',
    # 大数据处理（项目不需要）
    'dask', 'distributed',
    'pyspark',
    # 测试框架
    'pytest', 'unittest', 'mock',
    # Jupyter 相关
    'jupyter', 'notebook', 'jupyterlab',
    'ipython', 'ipykernel',
    'nbformat', 'nbconvert',
    # 文档工具
    'sphinx', 'docutils',
    # 其他不需要的
    'numba',
    'llvmlite',
    'zmq',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        # 包含 i18n 翻译文件
        ('src/i18n', 'src/i18n'),
        ('icon.ico', '.'),
    ],
    hiddenimports=[
        # PyQt5 相关
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
        # 数据库驱动
        'pymysql',
        'psycopg2',
        'pyodbc',
        'cx_Oracle',
        'duckdb',
        'sqlite3',
        'pyarrow',
        'pyarrow.parquet',
        'pyarrow.lib',
        'pyarrow.types',
        # 其他依赖
        'requests',
        'pandas',
        'openpyxl',
        'openpyxl.cell',
        'openpyxl.workbook',
        'openpyxl.worksheet',
        'openpyxl.worksheet._read_only',
        'openpyxl.styles',
        'openpyxl.utils',
        'dateutil',
        'dateutil.parser',
        # 项目模块
        'src.core',
        'src.core.db_connector',
        'src.core.db_connector_mysql',
        'src.core.db_connector_starrocks',
        'src.core.db_connector_postgres',
        'src.core.db_connector_sqlserver',
        'src.core.db_connector_oracle',
        'src.core.db_connector_sqlite',
        'src.core.db_connector_duckdb',
        'src.core.sql_executor',
        'src.core.insert_generator',
        'src.core.file_exporter',
        'src.core.ai_sql_generator',
        'src.core.db_exporter',
        'src.core.cross_db_executor',
        'src.core.config_manager',
        'src.gui',
        'src.gui.main_window',
        'src.gui.ai_config_dialog',
        'src.gui.cross_db_dialog',
        'src.gui.query_tab',
        'src.gui.file_import_dialog',
        'src.gui.sql_highlighter',
        'src.i18n',
        'src.i18n.language_manager',
        'src.i18n.translations',
        'src.utils',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['rthooks/pyi_rth_duckdb.py'],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='DataMaster',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # 临时启用控制台以查看错误信息
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',  # 数据库图标
)
