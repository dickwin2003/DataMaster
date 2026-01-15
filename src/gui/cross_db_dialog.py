"""
跨库传输对话框 - 在不同数据库之间传输数据
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QPushButton, QComboBox, QTextEdit, QGroupBox, QMessageBox,
    QProgressBar, QCheckBox, QSpinBox
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
import time


class I18nMixin:
    """国际化混入类"""
    @property
    def tr(self):
        """获取翻译方法"""
        # 从主窗口获取语言管理器
        if hasattr(self, 'language_manager'):
            return self.language_manager.get_text
        # 如果没有，返回一个简单的回退方法
        def fallback(key, *args):
            return key.format(*args) if args else key
        return fallback


class CrossDBTransferThread(QThread):
    """跨库传输线程"""
    progress = pyqtSignal(int, str)  # 进度, 消息
    finished = pyqtSignal(bool, str)  # 成功, 消息

    def __init__(self, source_connector, target_connector, sql, target_table,
                 batch_size=1000, create_table=True, tr=None):
        super().__init__()
        self.source_connector = source_connector
        self.target_connector = target_connector
        self.sql = sql
        self.target_table = target_table
        self.batch_size = batch_size
        self.create_table = create_table
        # 翻译函数
        self.tr = tr or (lambda key, *args: key.format(*args) if args else key)

    def run(self):
        try:
            # 1. 从源数据库查询数据
            self.progress.emit(10, self.tr('cross_db_querying_source'))
            source_conn = self.source_connector.get_connection()
            source_cursor = source_conn.cursor()
            source_cursor.execute(self.sql)

            # 获取列信息
            columns = [desc[0] for desc in source_cursor.description]
            self.progress.emit(20, self.tr('cross_db_got_columns', len(columns)))

            # 2. 如果需要，创建目标表
            if self.create_table:
                self.progress.emit(30, self.tr('cross_db_creating_table'))
                self._create_target_table(columns, source_cursor.description)

            # 3. 批量插入数据
            self.progress.emit(40, self.tr('cross_db_transferring_data'))
            total_rows = 0
            batch = []

            while True:
                rows = source_cursor.fetchmany(self.batch_size)
                if not rows:
                    break

                batch.extend(rows)

                # 批量插入
                if len(batch) >= self.batch_size:
                    self._insert_batch(columns, batch)
                    total_rows += len(batch)
                    progress_pct = min(40 + int(total_rows / 1000) * 5, 90)
                    self.progress.emit(progress_pct, self.tr('cross_db_transferred_n_rows', total_rows))
                    batch = []

            # 插入剩余数据
            if batch:
                self._insert_batch(columns, batch)
                total_rows += len(batch)

            source_cursor.close()

            self.progress.emit(100, self.tr('cross_db_transfer_complete', total_rows))
            self.finished.emit(True, self.tr('cross_db_transfer_success', total_rows, self.target_table))

        except Exception as e:
            self.finished.emit(False, self.tr('cross_db_transfer_failed', str(e)))
    
    def _create_target_table(self, columns, description):
        """创建目标表"""
        # 获取目标数据库类型
        target_db_type = "MySQL"
        if hasattr(self.target_connector, 'get_database_type'):
            target_db_type = self.target_connector.get_database_type()
        
        # 构建 CREATE TABLE 语句
        col_defs = []
        for i, col_name in enumerate(columns):
            col_type = self._map_column_type(description[i], target_db_type)
            col_defs.append(f"{col_name} {col_type}")
        
        create_sql = f"CREATE TABLE IF NOT EXISTS {self.target_table} ({', '.join(col_defs)})"
        
        target_conn = self.target_connector.get_connection()
        target_cursor = target_conn.cursor()
        target_cursor.execute(create_sql)
        target_conn.commit()
        target_cursor.close()
    
    def _map_column_type(self, col_desc, target_db_type):
        """映射列类型到目标数据库"""
        # col_desc: (name, type_code, display_size, internal_size, precision, scale, null_ok)
        type_code = col_desc[1]
        
        # 简化的类型映射
        if target_db_type == 'DuckDB':
            # DuckDB 类型映射
            type_map = {
                0: 'INTEGER',      # NUMBER
                1: 'VARCHAR',      # STRING
                2: 'INTEGER',      # NUMBER
                3: 'INTEGER',      # NUMBER
                4: 'TIMESTAMP',    # DATETIME
                5: 'DATE',         # DATE
                12: 'TIMESTAMP',   # DATETIME
                253: 'VARCHAR',    # VARCHAR
                254: 'VARCHAR',    # STRING
            }
            return type_map.get(type_code, 'VARCHAR')
        else:
            # MySQL/StarRocks 类型映射
            type_map = {
                0: 'INT',
                1: 'VARCHAR(255)',
                2: 'INT',
                3: 'BIGINT',
                4: 'DATETIME',
                5: 'DATE',
                12: 'DATETIME',
                253: 'VARCHAR(255)',
                254: 'TEXT',
            }
            return type_map.get(type_code, 'VARCHAR(255)')
    
    def _insert_batch(self, columns, batch):
        """批量插入数据"""
        if not batch:
            return
        
        target_conn = self.target_connector.get_connection()
        target_cursor = target_conn.cursor()
        
        # 构建 INSERT 语句
        placeholders = ', '.join(['?' if hasattr(self.target_connector, 'get_database_type') 
                                  and self.target_connector.get_database_type() in ['SQLite', 'DuckDB']
                                  else '%s'] * len(columns))
        insert_sql = f"INSERT INTO {self.target_table} ({', '.join(columns)}) VALUES ({placeholders})"
        
        # 批量插入
        target_cursor.executemany(insert_sql, batch)
        target_conn.commit()
        target_cursor.close()


class CrossDBTransferDialog(QDialog, I18nMixin):
    """跨库传输对话框"""

    def __init__(self, parent, connections, active_connectors, language_manager):
        super().__init__(parent)
        self.language_manager = language_manager
        self.connections = connections
        self.active_connectors = active_connectors
        self.transfer_thread = None
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle(self.tr('cross_db_title'))
        self.setModal(True)
        self.resize(700, 600)

        layout = QVBoxLayout()

        # 说明
        info_label = QLabel(self.tr('cross_db_info'))
        info_label.setStyleSheet("color: #666; padding: 10px; background: #f0f0f0; border-radius: 5px;")
        layout.addWidget(info_label)

        # 源数据库配置
        source_group = QGroupBox(self.tr('cross_db_source'))
        source_layout = QFormLayout()

        self.source_combo = QComboBox()
        self.source_combo.addItems(list(self.connections.keys()))
        self.source_combo.currentTextChanged.connect(self.on_source_changed)
        source_layout.addRow(self.tr('cross_db_connection'), self.source_combo)

        self.source_status = QLabel(self.tr('cross_db_status_not_connected'))
        self.source_status.setStyleSheet("color: #999;")
        source_layout.addRow(self.tr('cross_db_status'), self.source_status)

        source_group.setLayout(source_layout)
        layout.addWidget(source_group)

        # SQL 查询
        sql_group = QGroupBox(self.tr('cross_db_source_sql'))
        sql_layout = QVBoxLayout()

        self.sql_edit = QTextEdit()
        self.sql_edit.setPlaceholderText(self.tr('cross_db_sql_placeholder'))
        self.sql_edit.setMaximumHeight(150)
        sql_layout.addWidget(self.sql_edit)

        sql_group.setLayout(sql_layout)
        layout.addWidget(sql_group)

        # 目标数据库配置
        target_group = QGroupBox(self.tr('cross_db_target'))
        target_layout = QFormLayout()

        self.target_combo = QComboBox()
        self.target_combo.addItems(list(self.connections.keys()))
        self.target_combo.currentTextChanged.connect(self.on_target_changed)
        target_layout.addRow(self.tr('cross_db_connection'), self.target_combo)

        self.target_status = QLabel(self.tr('cross_db_status_not_connected'))
        self.target_status.setStyleSheet("color: #999;")
        target_layout.addRow(self.tr('cross_db_status'), self.target_status)

        from PyQt5.QtWidgets import QLineEdit
        self.target_table = QLineEdit()
        self.target_table.setPlaceholderText(self.tr('cross_db_target_table_placeholder'))
        target_layout.addRow(self.tr('cross_db_target_table'), self.target_table)

        target_group.setLayout(target_layout)
        layout.addWidget(target_group)

        # 传输选项
        options_group = QGroupBox(self.tr('cross_db_options'))
        options_layout = QFormLayout()

        self.create_table_check = QCheckBox(self.tr('cross_db_auto_create_table'))
        self.create_table_check.setChecked(True)
        options_layout.addRow("", self.create_table_check)

        self.batch_size_spin = QSpinBox()
        self.batch_size_spin.setRange(100, 10000)
        self.batch_size_spin.setValue(1000)
        self.batch_size_spin.setSuffix(self.tr('cross_db_batch_rows'))
        options_layout.addRow(self.tr('cross_db_batch_size'), self.batch_size_spin)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.progress_label = QLabel("")
        self.progress_label.setVisible(False)
        layout.addWidget(self.progress_label)

        # 按钮
        buttons = QHBoxLayout()

        self.start_btn = QPushButton(self.tr('cross_db_start_transfer'))
        self.start_btn.clicked.connect(self.start_transfer)
        self.start_btn.setStyleSheet("background: #4CAF50; color: white; padding: 8px 20px; font-weight: bold;")
        buttons.addWidget(self.start_btn)

        self.close_btn = QPushButton(self.tr('cross_db_close'))
        self.close_btn.clicked.connect(self.reject)
        buttons.addWidget(self.close_btn)

        buttons.addStretch()
        layout.addLayout(buttons)

        self.setLayout(layout)

        # 初始化状态
        self.on_source_changed(self.source_combo.currentText())
        self.on_target_changed(self.target_combo.currentText())
    
    def on_source_changed(self, name):
        """源连接改变"""
        if name in self.active_connectors:
            self.source_status.setText(self.tr('cross_db_status_connected'))
            self.source_status.setStyleSheet("color: #4CAF50; font-weight: bold;")
        else:
            self.source_status.setText("✗ " + self.tr('cross_db_status_not_connected'))
            self.source_status.setStyleSheet("color: #f44336;")

    def on_target_changed(self, name):
        """目标连接改变"""
        if name in self.active_connectors:
            self.target_status.setText(self.tr('cross_db_status_connected'))
            self.target_status.setStyleSheet("color: #4CAF50; font-weight: bold;")
        else:
            self.target_status.setText("✗ " + self.tr('cross_db_status_not_connected'))
            self.target_status.setStyleSheet("color: #f44336;")
    
    def start_transfer(self):
        """开始传输"""
        # 验证输入
        source_name = self.source_combo.currentText()
        target_name = self.target_combo.currentText()
        sql = self.sql_edit.toPlainText().strip()
        target_table = self.target_table.text().strip()

        if not source_name or not target_name:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_select_source_target'))
            return

        if source_name == target_name:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_same_db'))
            return

        if source_name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_source_not_connected', source_name))
            return

        if target_name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_target_not_connected', target_name))
            return

        if not sql:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_enter_sql'))
            return

        if not sql.strip().upper().startswith('SELECT'):
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_select_only'))
            return

        if not target_table:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('cross_db_warning_enter_target_table'))
            return

        # 确认传输
        reply = QMessageBox.question(
            self, self.tr('cross_db_confirm_transfer'),
            self.tr('cross_db_confirm_transfer_msg', source_name, target_name, target_table),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # 禁用按钮
        self.start_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_label.setVisible(True)
        self.progress_bar.setValue(0)

        # 创建传输线程
        self.transfer_thread = CrossDBTransferThread(
            self.active_connectors[source_name],
            self.active_connectors[target_name],
            sql,
            target_table,
            self.batch_size_spin.value(),
            self.create_table_check.isChecked(),
            self.tr  # 传入翻译函数
        )

        self.transfer_thread.progress.connect(self.on_progress)
        self.transfer_thread.finished.connect(self.on_finished)
        self.transfer_thread.start()
    
    def on_progress(self, value, message):
        """更新进度"""
        self.progress_bar.setValue(value)
        self.progress_label.setText(message)
    
    def on_finished(self, success, message):
        """传输完成"""
        self.start_btn.setEnabled(True)

        if success:
            QMessageBox.information(self, self.tr('dialog_success'), message)
            self.accept()
        else:
            QMessageBox.critical(self, self.tr('dialog_error'), message)
            self.progress_bar.setVisible(False)
            self.progress_label.setVisible(False)
