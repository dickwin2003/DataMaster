"""
文件导入对话框 - 支持 CSV、JSON、Excel 和 Parquet 文件导入
"""
import csv
import json
from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QTableWidget, QTableWidgetItem, QComboBox,
    QLineEdit, QCheckBox, QMessageBox, QGroupBox, QListWidget,
    QSplitter, QHeaderView, QProgressBar, QWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont


class I18nMixin:
    """国际化混入类"""
    def _tr(self, key, *args):
        """获取翻译文本（使用 _tr 避免与 PyQt5 的 tr 冲突）"""
        if hasattr(self, 'language_manager') and self.language_manager:
            return self.language_manager.tr(key, *args)
        # 回退：直接使用格式化
        return key.format(*args) if args else key


class FileImportThread(QThread):
    """文件导入线程"""
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(bool, str, int)

    def __init__(self, connector, table_name, columns, data, import_mode="create", tr_func=None):
        super().__init__()
        self.connector = connector
        self.table_name = table_name
        self.columns = columns
        self.data = data
        self.import_mode = import_mode  # create, append, replace
        # 翻译函数
        self._tr_func = tr_func or (lambda key, *args: key.format(*args) if args else key)

    def run(self):
        try:
            from core.sql_executor import SQLExecutor

            executor = SQLExecutor(self.connector)

            # 获取数据库类型，决定使用的引号类型
            db_type = "MySQL"
            if hasattr(self.connector, 'get_database_type'):
                db_type = self.connector.get_database_type()

            # 根据数据库类型选择标识符引号
            if db_type in ['MySQL', 'StarRocks']:
                quote = '`'  # MySQL 使用反引号
            elif db_type in ['SQLite', 'DuckDB']:
                quote = '"'  # SQLite 和 DuckDB 使用双引号
            else:
                quote = '"'  # 默认使用双引号

            # 根据导入模式处理
            if self.import_mode == "create":
                # 创建新表
                self.progress.emit(10, self._tr_func('file_import_creating_table'))

                column_defs = []
                for col in self.columns:
                    column_defs.append(f'{quote}{col}{quote} TEXT')

                create_sql = f"CREATE TABLE IF NOT EXISTS {quote}{self.table_name}{quote} ({', '.join(column_defs)})"
                success, message = executor.execute(create_sql)

                if not success:
                    self.finished.emit(False, self._tr_func('file_import_create_table_failed', message), 0)
                    return

            elif self.import_mode == "replace":
                # 清空现有表
                self.progress.emit(10, self._tr_func('file_import_emptying_table'))
                delete_sql = f"DELETE FROM {quote}{self.table_name}{quote}"
                success, message = executor.execute(delete_sql)

                if not success:
                    self.finished.emit(False, self._tr_func('file_import_empty_failed', message), 0)
                    return

            # append 模式不需要额外操作，直接插入数据

            # 插入数据
            self.progress.emit(30, self._tr_func('file_import_inserting_data', len(self.data)))

            batch_size = 1000
            total_inserted = 0

            # 获取连接和游标
            connection = self.connector.get_connection()
            cursor = connection.cursor()

            # 根据数据库类型选择占位符
            if db_type in ['MySQL', 'StarRocks']:
                placeholder = '%s'
            else:
                placeholder = '?'

            for i in range(0, len(self.data), batch_size):
                batch = self.data[i:i + batch_size]

                # 构建批量插入语句
                placeholders = ', '.join([placeholder for _ in self.columns])
                insert_sql = f"INSERT INTO {quote}{self.table_name}{quote} ({', '.join([f'{quote}{c}{quote}' for c in self.columns])}) VALUES ({placeholders})"

                # 执行批量插入
                for row in batch:
                    # 转换为元组
                    values = tuple(str(row.get(col, '')) for col in self.columns)

                    # 直接使用连接器执行，不使用 SQLExecutor
                    try:
                        cursor.execute(insert_sql, values)
                        total_inserted += 1
                    except Exception as e:
                        # 记录错误但继续
                        import traceback
                        print(f"插入失败: {str(e)}")
                        print(f"SQL: {insert_sql}")
                        print(f"值: {values}")
                        print(traceback.format_exc())
                        continue

                # 批量提交
                try:
                    connection.commit()
                except Exception as e:
                    import traceback
                    print(f"提交失败: {str(e)}")
                    print(traceback.format_exc())

                progress_pct = 30 + int((i + len(batch)) / len(self.data) * 60)
                self.progress.emit(progress_pct, self._tr_func('file_import_inserted_n_of_m', total_inserted, len(self.data)))

            self.progress.emit(100, self._tr_func('file_import_complete'))
            self.finished.emit(True, self._tr_func('file_import_success', total_inserted), total_inserted)

        except Exception as e:
            self.finished.emit(False, self._tr_func('file_import_failed', str(e)), 0)


class FileImportDialog(QDialog, I18nMixin):
    """文件导入对话框"""

    def __init__(self, parent=None, connector=None, language_manager=None):
        super().__init__(parent)
        self.language_manager = language_manager
        self.connector = connector
        self.file_path = None
        self.file_type = None
        self.parsed_data = []
        self.all_columns = []
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle(self._tr('file_import_title'))
        self.resize(900, 700)

        layout = QVBoxLayout()

        # 文件选择区域
        file_group = QGroupBox("1. " + self._tr('file_import_select_file'))
        file_layout = QHBoxLayout()

        self.file_path_input = QLineEdit()
        self.file_path_input.setReadOnly(True)
        self.file_path_input.setPlaceholderText(self._tr('file_import_support_types'))
        file_layout.addWidget(self.file_path_input)

        browse_btn = QPushButton(self._tr('browse'))
        browse_btn.clicked.connect(self.browse_file)
        file_layout.addWidget(browse_btn)

        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # 分割器
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：字段选择
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)

        fields_group = QGroupBox("2. " + self._tr('file_import_column_name'))
        fields_layout = QVBoxLayout()

        # 全选/取消全选
        select_layout = QHBoxLayout()
        select_all_btn = QPushButton(self._tr('select_all'))
        select_all_btn.clicked.connect(self.select_all_fields)
        select_layout.addWidget(select_all_btn)

        deselect_all_btn = QPushButton(self._tr('cancel_select_all'))
        deselect_all_btn.clicked.connect(self.deselect_all_fields)
        select_layout.addWidget(deselect_all_btn)
        select_layout.addStretch()
        fields_layout.addLayout(select_layout)

        # 字段列表
        self.fields_list = QListWidget()
        fields_layout.addWidget(self.fields_list)

        fields_group.setLayout(fields_layout)
        left_layout.addWidget(fields_group)

        splitter.addWidget(left_panel)

        # 右侧：数据预览
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)

        preview_group = QGroupBox("3. " + self._tr('file_import_preview'))
        preview_layout = QVBoxLayout()

        self.preview_table = QTableWidget()
        self.preview_table.setAlternatingRowColors(True)
        preview_layout.addWidget(self.preview_table)

        preview_group.setLayout(preview_layout)
        right_layout.addWidget(preview_group)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        layout.addWidget(splitter)

        # 导入设置
        import_group = QGroupBox("4. " + self._tr('menu_import_file'))
        import_layout = QVBoxLayout()

        # 数据库选择（仅 MySQL/StarRocks 显示）
        db_select_layout = QHBoxLayout()
        db_select_layout.addWidget(QLabel(self._tr('databases_list')))

        self.database_combo = QComboBox()
        self.database_combo.currentTextChanged.connect(self.on_database_changed)
        db_select_layout.addWidget(self.database_combo)
        db_select_layout.addStretch()
        import_layout.addLayout(db_select_layout)

        # 加载数据库列表
        self.load_databases()

        # 表选择方式
        table_mode_layout = QHBoxLayout()
        table_mode_layout.addWidget(QLabel(self._tr('file_import_import_mode')))

        self.table_mode_combo = QComboBox()
        self.table_mode_combo.addItem(self._tr('file_import_mode_create'))
        self.table_mode_combo.addItem(self._tr('file_import_mode_append'))
        self.table_mode_combo.currentTextChanged.connect(self.on_table_mode_changed)
        table_mode_layout.addWidget(self.table_mode_combo)
        table_mode_layout.addStretch()
        import_layout.addLayout(table_mode_layout)

        # 表名输入/选择
        table_select_layout = QHBoxLayout()
        table_select_layout.addWidget(QLabel(self._tr('file_import_table_name')))

        # 新建表名输入框
        self.table_name_input = QLineEdit()
        self.table_name_input.setPlaceholderText(self._tr('enter_table_name'))
        table_select_layout.addWidget(self.table_name_input)

        # 现有表选择下拉框
        self.existing_table_combo = QComboBox()
        self.existing_table_combo.setVisible(False)
        table_select_layout.addWidget(self.existing_table_combo)

        table_select_layout.addStretch()
        import_layout.addLayout(table_select_layout)

        # 导入模式（仅在选择现有表时显示）
        import_mode_layout = QHBoxLayout()
        import_mode_layout.addWidget(QLabel(self._tr('file_import_import_mode')))

        self.import_mode_combo = QComboBox()
        self.import_mode_combo.addItem(self._tr('file_import_mode_append'), "append")
        self.import_mode_combo.addItem(self._tr('file_import_mode_replace'), "replace")
        self.import_mode_combo.setVisible(False)
        import_mode_layout.addWidget(self.import_mode_combo)
        import_mode_layout.addStretch()
        import_layout.addLayout(import_mode_layout)

        import_group.setLayout(import_layout)
        layout.addWidget(import_group)

        # 加载现有表列表
        self.load_existing_tables()

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # 按钮
        button_layout = QHBoxLayout()

        self.import_btn = QPushButton(self._tr('file_import_import_btn'))
        self.import_btn.clicked.connect(self.start_import)
        self.import_btn.setEnabled(False)
        button_layout.addWidget(self.import_btn)
        
        close_btn = QPushButton(self._tr('file_import_close'))
        close_btn.clicked.connect(self.reject)
        button_layout.addWidget(close_btn)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def browse_file(self):
        """浏览文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, self._tr('file_import_select_file'), "",
            "Supported Files (*.csv *.json *.xlsx *.xls *.parquet);;CSV (*.csv);;JSON (*.json);;Excel (*.xlsx *.xls);;Parquet (*.parquet);;All Files (*)"
        )

        if file_path:
            self.file_path = file_path
            self.file_path_input.setText(file_path)

            # 根据扩展名判断文件类型
            ext = Path(file_path).suffix.lower()
            if ext == '.csv':
                self.file_type = 'csv'
                self.parse_csv()
            elif ext == '.json':
                self.file_type = 'json'
                self.parse_json()
            elif ext in ['.xlsx', '.xls']:
                self.file_type = 'excel'
                self.parse_excel()
            elif ext == '.parquet':
                self.file_type = 'parquet'
                self.parse_parquet()
            else:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_unsupported_format'))
    
    def parse_csv(self):
        """解析 CSV 文件"""
        try:
            with open(self.file_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                self.all_columns = list(reader.fieldnames) if reader.fieldnames else []
                self.parsed_data = list(reader)
            
            if not self.parsed_data:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_csv_empty'))
                return
            
            # 自动设置表名
            table_name = Path(self.file_path).stem
            self.table_name_input.setText(table_name)
            
            # 更新字段列表
            self.update_fields_list()
            
            # 更新预览
            self.update_preview()
            
            # 启用导入按钮
            self.import_btn.setEnabled(True)
            
            # 显示成功消息
            QMessageBox.information(
                self, self._tr('dialog_success'),
                self._tr('file_import_success_parse_csv', len(self.all_columns), len(self.parsed_data))
            )
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            QMessageBox.critical(self, self._tr('dialog_error'), self._tr('file_import_failed_parse_csv', str(e), error_detail))
    
    def parse_json(self):
        """解析 JSON 文件"""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 处理不同的 JSON 结构
            if isinstance(data, list):
                # 数组格式
                self.parsed_data = self.flatten_json_list(data)
            elif isinstance(data, dict):
                # 对象格式，检查是否有数组字段
                self.parsed_data = self.flatten_json_dict(data)
            else:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_unsupported_json'))
                return
            
            if not self.parsed_data:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_json_empty'))
                return
            
            # 提取所有字段
            self.all_columns = list(self.parsed_data[0].keys()) if self.parsed_data else []
            
            # 自动设置表名
            table_name = Path(self.file_path).stem
            self.table_name_input.setText(table_name)
            
            # 更新字段列表
            self.update_fields_list()
            
            # 更新预览
            self.update_preview()
            
            # 启用导入按钮
            self.import_btn.setEnabled(True)
            
            # 显示成功消息
            QMessageBox.information(
                self, self._tr('dialog_success'), 
                self._tr('file_import_success_parse_json', len(self.all_columns), len(self.parsed_data))
            )
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            QMessageBox.critical(self, self._tr('dialog_error'), self._tr('file_import_failed_parse_json', str(e), error_detail))
    
    def parse_excel(self):
        """解析 Excel 文件"""
        try:
            # 尝试使用 openpyxl 读取 Excel
            try:
                import openpyxl
                workbook = openpyxl.load_workbook(self.file_path, read_only=True, data_only=True)
                sheet = workbook.active
                
                # 获取表头
                headers = []
                for cell in sheet[1]:
                    headers.append(str(cell.value) if cell.value is not None else f"Column_{len(headers)+1}")
                
                self.all_columns = headers
                
                # 读取数据
                self.parsed_data = []
                for row in sheet.iter_rows(min_row=2, values_only=True):
                    row_dict = {}
                    for i, value in enumerate(row):
                        if i < len(headers):
                            row_dict[headers[i]] = str(value) if value is not None else ""
                    if any(row_dict.values()):  # 跳过空行
                        self.parsed_data.append(row_dict)
                
                workbook.close()
                
            except ImportError:
                # 如果没有 openpyxl，尝试使用 pandas
                try:
                    import pandas as pd
                    df = pd.read_excel(self.file_path)
                    
                    # 转换为字典列表
                    self.all_columns = list(df.columns)
                    self.parsed_data = df.fillna('').astype(str).to_dict('records')
                    
                except ImportError:
                    QMessageBox.critical(
                        self, self._tr('dialog_error'), 
                        "Excel requires openpyxl or pandas library\n\n"
                        "Install with:\n"
                        "pip install openpyxl\n"
                        "or\n"
                        "pip install pandas openpyxl"
                    )
                    return
            
            if not self.parsed_data:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_excel_empty'))
                return
            
            # 自动设置表名
            table_name = Path(self.file_path).stem
            self.table_name_input.setText(table_name)
            
            # 更新字段列表
            self.update_fields_list()
            
            # 更新预览
            self.update_preview()
            
            # 启用导入按钮
            self.import_btn.setEnabled(True)
            
            # 显示成功消息
            QMessageBox.information(
                self, self._tr('dialog_success'), 
                self._tr('file_import_success_parse_excel', '', len(self.all_columns), len(self.parsed_data))
            )
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            QMessageBox.critical(self, self._tr('dialog_error'), self._tr('file_import_failed_parse_excel', str(e), error_detail))

    def parse_parquet(self):
        """解析 Parquet 文件"""
        try:
            # 尝试使用 pandas 读取 Parquet
            try:
                import pandas as pd
                import pyarrow.parquet as pq
                # 显式使用 pyarrow 引擎
                df = pd.read_parquet(self.file_path, engine='pyarrow')

                # 转换为字典列表
                self.all_columns = list(df.columns)
                self.parsed_data = df.fillna('').astype(str).to_dict('records')

            except ImportError as e:
                QMessageBox.critical(
                    self, self._tr('dialog_error'),
                    f"Parquet requires pandas and pyarrow libraries\n\n"
                    f"Missing module: {str(e)}\n\n"
                    f"Install with:\n"
                    f"pip install pandas pyarrow"
                )
                return

            if not self.parsed_data:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_parquet_empty'))
                return

            # 自动设置表名
            table_name = Path(self.file_path).stem
            self.table_name_input.setText(table_name)

            # 更新字段列表
            self.update_fields_list()

            # 更新预览
            self.update_preview()

            # 启用导入按钮
            self.import_btn.setEnabled(True)

            # 显示成功消息
            QMessageBox.information(
                self, self._tr('dialog_success'),
                self._tr('file_import_success_parse_parquet', len(self.all_columns), len(self.parsed_data))
            )

        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            QMessageBox.critical(self, self._tr('dialog_error'), self._tr('file_import_failed_parse_parquet', str(e), error_detail))

    def flatten_json_list(self, data):
        """展平 JSON 数组"""
        result = []
        for item in data:
            flattened = self.flatten_dict(item)
            result.append(flattened)
        return result
    
    def flatten_json_dict(self, data):
        """展平 JSON 对象"""
        result = []
        
        # 查找数组字段
        array_fields = {k: v for k, v in data.items() if isinstance(v, list)}
        scalar_fields = {k: v for k, v in data.items() if not isinstance(v, list)}
        
        if array_fields:
            # 有数组字段，展开数组
            for key, array in array_fields.items():
                for item in array:
                    row = scalar_fields.copy()
                    if isinstance(item, dict):
                        # 展平嵌套对象
                        flattened_item = self.flatten_dict(item, prefix=key)
                        row.update(flattened_item)
                    else:
                        row[key] = str(item)
                    result.append(row)
        else:
            # 没有数组字段，只有一行
            result.append(self.flatten_dict(data))
        
        return result
    
    def flatten_dict(self, d, prefix=''):
        """递归展平嵌套字典"""
        result = {}
        for key, value in d.items():
            new_key = f"{prefix}.{key}" if prefix else key
            
            if isinstance(value, dict):
                # 递归展平嵌套对象
                result.update(self.flatten_dict(value, new_key))
            elif isinstance(value, list):
                # 数组转为 JSON 字符串
                result[new_key] = json.dumps(value, ensure_ascii=False)
            else:
                result[new_key] = str(value) if value is not None else ''
        
        return result
    
    def update_fields_list(self):
        """更新字段列表"""
        self.fields_list.clear()
        
        for col in self.all_columns:
            # 创建列表项
            from PyQt5.QtWidgets import QListWidgetItem
            list_item = QListWidgetItem(self.fields_list)
            
            # 创建复选框
            checkbox = QCheckBox(col)
            checkbox.setChecked(True)
            checkbox.stateChanged.connect(self.update_preview)
            
            # 设置为列表项的 widget
            self.fields_list.setItemWidget(list_item, checkbox)
    
    def update_preview(self):
        """更新数据预览"""
        # 获取选中的字段
        selected_columns = self.get_selected_columns()
        
        if not selected_columns:
            self.preview_table.setRowCount(0)
            self.preview_table.setColumnCount(0)
            return
        
        # 显示前 100 行
        preview_data = self.parsed_data[:100]
        
        self.preview_table.setRowCount(len(preview_data))
        self.preview_table.setColumnCount(len(selected_columns))
        self.preview_table.setHorizontalHeaderLabels(selected_columns)
        
        for row_idx, row_data in enumerate(preview_data):
            for col_idx, col_name in enumerate(selected_columns):
                value = row_data.get(col_name, '')
                item = QTableWidgetItem(str(value))
                self.preview_table.setItem(row_idx, col_idx, item)
        
        # 自动调整列宽
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    
    def get_selected_columns(self):
        """获取选中的字段"""
        selected = []
        for i in range(self.fields_list.count()):
            item = self.fields_list.item(i)
            widget = self.fields_list.itemWidget(item)
            if isinstance(widget, QCheckBox) and widget.isChecked():
                selected.append(widget.text())
        return selected
    
    def select_all_fields(self):
        """全选字段"""
        for i in range(self.fields_list.count()):
            item = self.fields_list.item(i)
            widget = self.fields_list.itemWidget(item)
            if isinstance(widget, QCheckBox):
                widget.setChecked(True)
        self.update_preview()
    
    def deselect_all_fields(self):
        """取消全选字段"""
        for i in range(self.fields_list.count()):
            item = self.fields_list.item(i)
            widget = self.fields_list.itemWidget(item)
            if isinstance(widget, QCheckBox):
                widget.setChecked(False)
        self.update_preview()
    
    def load_databases(self):
        """加载数据库列表"""
        try:
            if not self.connector or not self.connector.is_connected():
                self.database_combo.setVisible(False)
                return
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.connector, 'get_database_type'):
                db_type = self.connector.get_database_type()
            
            # 只有 MySQL/StarRocks 支持多数据库
            if db_type not in ['MySQL', 'StarRocks']:
                self.database_combo.setVisible(False)
                return
            
            connection = self.connector.get_connection()
            cursor = connection.cursor()
            
            # 获取当前数据库
            cursor.execute("SELECT DATABASE()")
            current_db = cursor.fetchone()
            current_db_name = current_db[0] if current_db and current_db[0] else None
            
            # 获取所有数据库
            cursor.execute("SHOW DATABASES")
            databases = [row[0] for row in cursor.fetchall()]
            
            cursor.close()
            
            # 填充下拉框
            self.database_combo.clear()
            for db in databases:
                self.database_combo.addItem(db)
                if db == current_db_name:
                    self.database_combo.setCurrentText(db)
            
            self.database_combo.setVisible(True)
        
        except Exception as e:
            self.database_combo.setVisible(False)
    
    def on_database_changed(self, database_name):
        """数据库改变时重新加载表列表"""
        if not database_name:
            return
        
        try:
            if not self.connector or not self.connector.is_connected():
                return
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.connector, 'get_database_type'):
                db_type = self.connector.get_database_type()
            
            if db_type in ['MySQL', 'StarRocks']:
                connection = self.connector.get_connection()
                cursor = connection.cursor()
                cursor.execute(f"USE `{database_name}`")
                cursor.close()
            
            # 重新加载表列表
            self.load_existing_tables()
        
        except Exception as e:
            pass
    
    def load_existing_tables(self):
        """加载现有表列表"""
        try:
            if not self.connector or not self.connector.is_connected():
                return
            
            connection = self.connector.get_connection()
            cursor = connection.cursor()
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.connector, 'get_database_type'):
                db_type = self.connector.get_database_type()
            
            # 获取表列表
            tables = []
            if db_type in ['MySQL', 'StarRocks']:
                # 使用选中的数据库
                selected_db = self.database_combo.currentText() if self.database_combo.isVisible() else None
                if selected_db:
                    cursor.execute(f"SHOW TABLES FROM `{selected_db}`")
                else:
                    cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            elif db_type == 'SQLite':
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
                tables = [row[0] for row in cursor.fetchall()]
            elif db_type == 'DuckDB':
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            
            cursor.close()
            
            # 填充下拉框
            self.existing_table_combo.clear()
            self.existing_table_combo.addItem(self._tr('file_import_warning_select_table'))
            for table in tables:
                self.existing_table_combo.addItem(table)
        
        except Exception as e:
            pass  # 静默失败
    
    def on_table_mode_changed(self, mode):
        """表模式改变"""
        if self.table_mode_combo.currentIndex() == 0:
            self.table_name_input.setVisible(True)
            self.existing_table_combo.setVisible(False)
            self.import_mode_combo.setVisible(False)
        else:  # 导入到现有表
            self.table_name_input.setVisible(False)
            self.existing_table_combo.setVisible(True)
            self.import_mode_combo.setVisible(True)
    
    def start_import(self):
        """开始导入"""
        if not self.connector or not self.connector.is_connected():
            QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_warning_not_connected'))
            return
        
        # 确保使用正确的数据库
        if self.database_combo.isVisible():
            selected_db = self.database_combo.currentText()
            if selected_db:
                try:
                    connection = self.connector.get_connection()
                    cursor = connection.cursor()
                    cursor.execute(f"USE `{selected_db}`")
                    cursor.close()
                except Exception as e:
                    QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_warning_switch_db_failed', str(e)))
                    return

        # 获取表名
        if self.table_mode_combo.currentText() == self._tr('file_import_mode_create'):
            table_name = self.table_name_input.text().strip()
            if not table_name:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_warning_enter_table_name'))
                return
            import_mode = "create"
        else:  # 导入到现有表
            if self.existing_table_combo.currentIndex() == 0:
                QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_warning_select_table'))
                return
            table_name = self.existing_table_combo.currentText()
            import_mode = self.import_mode_combo.currentData()

        selected_columns = self.get_selected_columns()
        if not selected_columns:
            QMessageBox.warning(self, self._tr('dialog_warning'), self._tr('file_import_warning_select_at_least_one'))
            return

        # 准备数据
        import_data = []
        for row in self.parsed_data:
            import_row = {col: row.get(col, '') for col in selected_columns}
            import_data.append(import_row)

        # 确认导入
        reply = QMessageBox.question(
            self, self._tr('file_import_confirm_import'),
            self._tr('file_import_confirm_import_msg', len(import_data), table_name),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # 开始导入
        self.import_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        self.import_thread = FileImportThread(
            self.connector, table_name, selected_columns, import_data, import_mode, self._tr
        )
        self.import_thread.progress.connect(self.on_import_progress)
        self.import_thread.finished.connect(self.on_import_finished)
        self.import_thread.start()

    def on_import_progress(self, percent, message):
        """导入进度"""
        self.progress_bar.setValue(percent)
        self.statusBar().showMessage(message) if hasattr(self, 'statusBar') else None

    def on_import_finished(self, success, message, count):
        """导入完成"""
        self.progress_bar.setVisible(False)
        self.import_btn.setEnabled(True)

        if success:
            QMessageBox.information(self, self._tr('file_import_success_title'), message)
            self.accept()
        else:
            QMessageBox.critical(self, self._tr('file_import_error_title'), message)
