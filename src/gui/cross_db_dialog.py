"""
跨库传输对话框 - 在不同数据库之间传输数据
"""
from PyQt5.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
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
        if hasattr(self, 'language_manager') and self.language_manager:
            return self.language_manager.tr
        # 如果没有，返回一个简单的回退方法
        def fallback(key, *args):
            return key.format(*args) if args else key
        return fallback


def _sanitize_value(val):
    """将 DuckDB / numpy 等特殊类型转为 Python 原生类型，避免 pymysql 序列化失败"""
    if val is None:
        return None
    t = type(val).__name__
    if t in ('int64', 'int32', 'int16', 'int8', 'uint64', 'uint32', 'uint16', 'uint8'):
        return int(val)
    if t in ('float64', 'float32', 'float16'):
        return float(val)
    if t == 'Decimal':
        return float(val)
    if t == 'bytes':
        return val
    if t in ('date', 'datetime', 'time', 'Timestamp'):
        return val
    if t == 'bool_':
        return bool(val)
    if t not in ('str', 'int', 'float', 'bool', 'NoneType', 'date', 'datetime', 'time',
                 'timedelta', 'Decimal', 'bytes', 'bytearray'):
        return str(val)
    return val


def _sanitize_rows(rows):
    """批量转换行数据"""
    return [tuple(_sanitize_value(v) for v in row) for row in rows]


def _map_column_type_str(type_name, target_db_type):
    """根据源数据库列类型名(字符串)映射到目标数据库类型。

    DuckDB cursor.description 返回的 type_code 是字符串 (如 'VARCHAR', 'BIGINT')，
    而 MySQL/pymysql 返回整数 type_code。此函数同时处理两种情况。
    """
    # 如果 type_name 是整数 (MySQL source)，用老的映射
    if isinstance(type_name, int):
        if target_db_type == 'DuckDB':
            int_map = {0: 'INTEGER', 1: 'VARCHAR', 2: 'INTEGER', 3: 'INTEGER',
                       4: 'TIMESTAMP', 5: 'DATE', 12: 'TIMESTAMP',
                       253: 'VARCHAR', 254: 'VARCHAR'}
            return int_map.get(type_name, 'VARCHAR')
        else:
            int_map = {0: 'INT', 1: 'VARCHAR(255)', 2: 'INT', 3: 'BIGINT',
                       4: 'DATETIME', 5: 'DATE', 12: 'DATETIME',
                       253: 'VARCHAR(255)', 254: 'TEXT'}
            return int_map.get(type_name, 'VARCHAR(255)')

    # type_name 是字符串 (DuckDB source)
    tn = str(type_name).upper()

    if target_db_type in ('DuckDB', 'SQLite'):
        # DuckDB/SQLite 目标 - 直接透传大部分类型
        str_map = {
            'BOOLEAN': 'BOOLEAN', 'BOOL': 'BOOLEAN',
            'TINYINT': 'TINYINT', 'SMALLINT': 'SMALLINT', 'INTEGER': 'INTEGER',
            'INT': 'INTEGER', 'BIGINT': 'BIGINT', 'HUGEINT': 'BIGINT',
            'FLOAT': 'FLOAT', 'DOUBLE': 'DOUBLE', 'DECIMAL': 'DECIMAL',
            'REAL': 'REAL', 'NUMERIC': 'NUMERIC',
            'VARCHAR': 'VARCHAR', 'TEXT': 'TEXT', 'STRING': 'VARCHAR',
            'DATE': 'DATE', 'TIME': 'TIME',
            'TIMESTAMP': 'TIMESTAMP', 'DATETIME': 'TIMESTAMP',
            'TIMESTAMP WITH TIME ZONE': 'TIMESTAMP',
            'BLOB': 'BLOB', 'BYTEA': 'BLOB',
            'UUID': 'VARCHAR', 'JSON': 'VARCHAR',
            'INTERVAL': 'VARCHAR',
        }
        for key, val in str_map.items():
            if key in tn:
                return val
        return 'VARCHAR'
    else:
        # MySQL/StarRocks/PostgreSQL 目标
        str_map = {
            'BOOLEAN': 'TINYINT(1)', 'BOOL': 'TINYINT(1)',
            'TINYINT': 'TINYINT', 'SMALLINT': 'SMALLINT', 'INTEGER': 'INT',
            'INT': 'INT', 'BIGINT': 'BIGINT', 'HUGEINT': 'BIGINT',
            'FLOAT': 'FLOAT', 'DOUBLE': 'DOUBLE', 'DECIMAL': 'DECIMAL(20,6)',
            'REAL': 'FLOAT', 'NUMERIC': 'DECIMAL(20,6)',
            'VARCHAR': 'VARCHAR(500)', 'TEXT': 'TEXT', 'STRING': 'VARCHAR(500)',
            'DATE': 'DATE', 'TIME': 'TIME',
            'TIMESTAMP': 'DATETIME', 'DATETIME': 'DATETIME',
            'TIMESTAMP WITH TIME ZONE': 'DATETIME',
            'BLOB': 'BLOB', 'BYTEA': 'BLOB',
            'UUID': 'VARCHAR(36)', 'JSON': 'JSON',
            'INTERVAL': 'VARCHAR(100)',
        }
        for key, val in str_map.items():
            if key in tn:
                return val
        return 'VARCHAR(255)'


class CrossDBTransferThread(QThread):
    """跨库传输线程 - 只负责向目标数据库写入数据（不访问源数据库）"""
    progress = pyqtSignal(int, str)  # 进度, 消息
    finished = pyqtSignal(bool, str)  # 成功, 消息

    def __init__(self, target_connector, prefetched_columns, prefetched_description,
                 prefetched_rows, target_table,
                 batch_size=1000, create_table=True, tr=None):
        super().__init__()
        self.target_connector = target_connector
        self.columns = prefetched_columns
        self.description = prefetched_description
        self.all_rows = prefetched_rows
        self.target_table = target_table
        self.batch_size = batch_size
        self.create_table = create_table
        self.tr = tr or (lambda key, *args: key.format(*args) if args else key)
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        try:
            # 1. 如果需要，创建目标表
            if self.create_table:
                self.progress.emit(10, self.tr('cross_db_creating_table'))
                self._create_target_table()

            # 2. 批量插入数据
            self.progress.emit(20, self.tr('cross_db_transferring_data'))
            total_rows = 0
            total = len(self.all_rows)

            for i in range(0, total, self.batch_size):
                if not self._is_running:
                    self.finished.emit(False, self.tr('cross_db_transfer_cancelled'))
                    return

                batch = self.all_rows[i:i + self.batch_size]
                self._insert_batch(batch)
                total_rows += len(batch)

                progress_pct = min(20 + int(total_rows / max(total, 1) * 75), 95)
                self.progress.emit(progress_pct, self.tr('cross_db_transferred_n_rows', total_rows))

            self.progress.emit(100, self.tr('cross_db_transfer_complete', total_rows))
            self.finished.emit(True, self.tr('cross_db_transfer_success', total_rows, self.target_table))

        except Exception as e:
            self.finished.emit(False, self.tr('cross_db_transfer_failed', str(e)))

    def _create_target_table(self):
        """创建目标表"""
        target_db_type = "MySQL"
        if hasattr(self.target_connector, 'get_database_type'):
            target_db_type = self.target_connector.get_database_type()

        col_defs = []
        for i, col_name in enumerate(self.columns):
            type_code = self.description[i][1] if i < len(self.description) else 'VARCHAR'
            col_type = _map_column_type_str(type_code, target_db_type)
            # 转义列名
            if target_db_type in ('MySQL', 'StarRocks'):
                col_defs.append(f"`{col_name}` {col_type}")
            elif target_db_type == 'PostgreSQL':
                col_defs.append(f'"{col_name}" {col_type}')
            else:
                col_defs.append(f"{col_name} {col_type}")

        create_sql = f"CREATE TABLE IF NOT EXISTS {self.target_table} ({', '.join(col_defs)})"

        target_conn = self.target_connector.get_connection()
        target_cursor = target_conn.cursor()
        target_cursor.execute(create_sql)
        target_conn.commit()
        target_cursor.close()

    def _insert_batch(self, batch):
        """批量插入数据"""
        if not batch:
            return

        target_conn = self.target_connector.get_connection()
        target_cursor = target_conn.cursor()

        target_db_type = ""
        if hasattr(self.target_connector, 'get_database_type'):
            target_db_type = self.target_connector.get_database_type()

        use_qmark = target_db_type in ('SQLite', 'DuckDB')
        placeholder = '?' if use_qmark else '%s'
        placeholders = ', '.join([placeholder] * len(self.columns))

        # 转义列名
        if target_db_type in ('MySQL', 'StarRocks'):
            col_names = ', '.join([f'`{c}`' for c in self.columns])
        elif target_db_type == 'PostgreSQL':
            col_names = ', '.join([f'"{c}"' for c in self.columns])
        else:
            col_names = ', '.join(self.columns)

        insert_sql = f"INSERT INTO {self.target_table} ({col_names}) VALUES ({placeholders})"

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

        # ── 在主线程中从源数据库预取数据 ──
        # DuckDB 连接不是线程安全的，不能在子线程中访问
        self.progress_label.setText(self.tr('cross_db_querying_source'))
        self.progress_bar.setValue(5)
        QApplication.processEvents()

        source_connector = self.active_connectors[source_name]
        try:
            source_conn = source_connector.get_connection()
            source_cursor = source_conn.cursor()
            source_cursor.execute(sql)

            columns = [desc[0] for desc in source_cursor.description]
            description = list(source_cursor.description)

            self.progress_label.setText(self.tr('cross_db_got_columns', len(columns)))
            self.progress_bar.setValue(10)
            QApplication.processEvents()

            # 一次性读取所有数据并转换类型
            raw_rows = source_cursor.fetchall()
            prefetched_rows = _sanitize_rows(raw_rows)
            source_cursor.close()

            self.progress_label.setText(self.tr('cross_db_transferred_n_rows', len(prefetched_rows)))
            self.progress_bar.setValue(15)
            QApplication.processEvents()

        except Exception as e:
            self.start_btn.setEnabled(True)
            self.progress_bar.setVisible(False)
            self.progress_label.setVisible(False)
            QMessageBox.critical(self, self.tr('dialog_error'),
                                 self.tr('cross_db_transfer_failed', str(e)))
            return

        # ── 在子线程中向目标数据库写入数据 ──
        self.transfer_thread = CrossDBTransferThread(
            self.active_connectors[target_name],
            columns,
            description,
            prefetched_rows,
            target_table,
            self.batch_size_spin.value(),
            self.create_table_check.isChecked(),
            self.tr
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
