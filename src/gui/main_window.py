"""
主窗口 GUI - Navicat 风格
左侧：数据源连接管理
右侧：SQL 编辑器 + 多结果集展示
"""
import sys
import os
from pathlib import Path
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QListWidget, QPushButton, QTextEdit, QTableWidget,
    QTableWidgetItem, QTabWidget, QLabel, QProgressBar, QMessageBox,
    QInputDialog, QDialog, QFormLayout, QLineEdit, QComboBox, QFileDialog,
    QHeaderView, QMenu, QAction, QToolBar, QStatusBar, QTreeWidget, QTreeWidgetItem,
    QPlainTextEdit, QCheckBox
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QRect, QSize
from PyQt5.QtGui import QFont, QIcon, QKeySequence, QColor, QPainter, QTextFormat, QTextDocument
from PyQt5.QtWidgets import QStyle
from .sql_highlighter import SQLHighlighter

# 自定义 TableWidgetItem 支持数值排序
class NumericTableWidgetItem(QTableWidgetItem):
    """支持数值排序的 TableWidgetItem"""
    def __init__(self, value):
        if value is None:
            super().__init__("NULL")
            self.numeric_value = None
        elif isinstance(value, (int, float)):
            super().__init__(str(value))
            self.numeric_value = value
        else:
            super().__init__(str(value))
            self.numeric_value = None
    
    def __lt__(self, other):
        """自定义排序比较"""
        if self.numeric_value is not None and other.numeric_value is not None:
            return self.numeric_value < other.numeric_value
        return super().__lt__(other)

# ==================== 资源路径辅助函数 ====================
def get_resource_path(relative_path):
    """获取资源文件的绝对路径
    开发环境:使用项目根目录
    打包环境:使用PyInstaller临时目录
    """
    if getattr(sys, 'frozen', False):
        # 打包后的环境 (PyInstaller)
        base_path = sys._MEIPASS
    else:
        # 开发环境
        base_path = Path(__file__).parent.parent.parent
    
    return os.path.join(base_path, relative_path)

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.db_connector import MySQLConnector
from core.db_connector_starrocks import StarRocksConnector
from core.db_connector_sqlite import SQLiteConnector
from core.db_connector_duckdb import DuckDBConnector
from core.db_connector_postgres import PostgreSQLConnector
from core.sql_executor import SQLExecutor
from core.insert_generator import InsertSQLGenerator, ReplaceSQLGenerator
from core.file_exporter import FileExporter
from core.ai_sql_generator import AISQLGenerator
from core.config_manager import ConfigManager
from core.cross_db_executor import CrossDBSQLExecutor
from core.db_exporter import DatabaseExporter
from gui.ai_config_dialog import AIConfigDialog
from gui.cross_db_dialog import CrossDBTransferDialog
from gui.file_import_dialog import FileImportDialog
from gui.query_tab import QueryTab
from i18n.language_manager import LanguageManager


# ==================== 带行号的 SQL 编辑器 ====================
class LineNumberArea(QWidget):
    """行号区域"""
    
    def __init__(self, editor):
        super().__init__(editor)
        self.code_editor = editor
    
    def sizeHint(self):
        return QSize(self.code_editor.line_number_area_width(), 0)
    
    def paintEvent(self, event):
        self.code_editor.line_number_area_paint_event(event)


class SQLEditorWithLineNumbers(QPlainTextEdit):
    """带行号的 SQL 编辑器，支持自动补全"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.line_number_area = LineNumberArea(self)
        
        # 连接信号
        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.cursorPositionChanged.connect(self.highlight_current_line)
        
        self.update_line_number_area_width(0)
        self.highlight_current_line()
        
        # SQL 自动补全
        from PyQt5.QtWidgets import QCompleter
        from PyQt5.QtCore import QStringListModel
        from .sql_highlighter import SQL_KEYWORDS, SQL_FUNCTIONS, SQL_TYPES
        
        all_words = sorted(set(
            [k.upper() for k in SQL_KEYWORDS] +
            [f.upper() for f in SQL_FUNCTIONS] +
            [t.upper() for t in SQL_TYPES]
        ))
        self._completer_model = QStringListModel(all_words)
        self._completer = QCompleter()
        self._completer.setModel(self._completer_model)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchStartsWith)
        self._completer.activated.connect(self._insert_completion)
        
        # 额外的表/列名词汇（由外部注入）
        self._extra_words = []
    
    def set_extra_completions(self, words):
        """设置额外的补全词汇（表名、列名等）"""
        from .sql_highlighter import SQL_KEYWORDS, SQL_FUNCTIONS, SQL_TYPES
        all_words = sorted(set(
            [k.upper() for k in SQL_KEYWORDS] +
            [f.upper() for f in SQL_FUNCTIONS] +
            [t.upper() for t in SQL_TYPES] +
            list(words)
        ))
        self._extra_words = list(words)
        self._completer_model.setStringList(all_words)
    
    def _insert_completion(self, completion):
        """插入补全文本"""
        tc = self.textCursor()
        # 获取当前正在输入的前缀长度
        prefix = self._get_word_under_cursor()
        # 删除已输入的前缀部分
        for _ in range(len(prefix)):
            tc.deletePreviousChar()
        tc.insertText(completion)
        self.setTextCursor(tc)
    
    def _get_word_under_cursor(self):
        """获取光标前的单词"""
        tc = self.textCursor()
        tc.movePosition(tc.StartOfWord, tc.KeepAnchor)
        return tc.selectedText()
    
    def keyPressEvent(self, event):
        """键盘事件 - 处理自动补全"""
        # 如果补全弹窗可见，让它处理回车/Tab/上下
        if self._completer.popup().isVisible():
            if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab,
                               Qt.Key_Up, Qt.Key_Down, Qt.Key_Escape):
                event.ignore()
                return
        
        super().keyPressEvent(event)
        
        # 触发补全
        prefix = self._get_word_under_cursor()
        if len(prefix) < 2:
            self._completer.popup().hide()
            return
        
        if prefix != self._completer.completionPrefix():
            self._completer.setCompletionPrefix(prefix)
            self._completer.popup().setCurrentIndex(
                self._completer.completionModel().index(0, 0))
        
        # 只有在有匹配项时才显示
        if self._completer.completionCount() > 0:
            cr = self.cursorRect()
            cr.setWidth(250)
            self._completer.complete(cr)
        else:
            self._completer.popup().hide()
    
    def line_number_area_width(self):
        """计算行号区域宽度"""
        digits = len(str(max(1, self.blockCount())))
        space = 10 + self.fontMetrics().horizontalAdvance('9') * digits
        return space
    
    def update_line_number_area_width(self, _):
        """更新行号区域宽度"""
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)
    
    def update_line_number_area(self, rect, dy):
        """更新行号区域"""
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)
    
    def resizeEvent(self, event):
        """调整大小事件"""
        super().resizeEvent(event)
        
        cr = self.contentsRect()
        self.line_number_area.setGeometry(QRect(cr.left(), cr.top(), 
                                                self.line_number_area_width(), cr.height()))
    
    def line_number_area_paint_event(self, event):
        """绘制行号"""
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor(240, 240, 240))
        
        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())
        
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(QColor(100, 100, 100))
                painter.drawText(0, top, self.line_number_area.width() - 5, 
                               self.fontMetrics().height(),
                               Qt.AlignRight, number)
            
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1
    
    def highlight_current_line(self):
        """高亮当前行"""
        extra_selections = []
        
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            
            line_color = QColor(232, 242, 254)
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        
        self.setExtraSelections(extra_selections)


# ==================== 连接配置对话框 ====================
class ConnectionDialog(QDialog):
    """连接配置对话框"""

    def __init__(self, parent=None, connection_data=None):
        super().__init__(parent)
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.connection_data = connection_data or {}
        self.init_ui()

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key

    def init_ui(self):
        self.setWindowTitle(self.tr('dialog_connection_config'))
        self.setModal(True)
        self.resize(400, 350)

        layout = QFormLayout()

        # 连接名称
        self.name_input = QLineEdit(self.connection_data.get('name', ''))
        layout.addRow(self.tr('conn_name_label'), self.name_input)

        # 数据库类型
        self.db_type_combo = QComboBox()
        self.db_type_combo.addItems(["MySQL", "StarRocks", "PostgreSQL", "SQLite", "DuckDB"])
        current_type = self.connection_data.get('db_type', 'MySQL')
        self.db_type_combo.setCurrentText(current_type)
        self.db_type_combo.currentTextChanged.connect(self.on_db_type_changed)
        layout.addRow(self.tr('conn_db_type_label'), self.db_type_combo)

        # 主机（仅网络数据库）
        self.host_label = QLabel(self.tr('conn_host_label'))
        self.host_input = QLineEdit(self.connection_data.get('host', 'localhost'))
        layout.addRow(self.host_label, self.host_input)

        # 端口（仅网络数据库）
        self.port_label = QLabel(self.tr('conn_port_label'))
        self.port_input = QLineEdit(str(self.connection_data.get('port', 3306)))
        layout.addRow(self.port_label, self.port_input)

        # 用户名（仅网络数据库）
        self.user_label = QLabel(self.tr('conn_user_label'))
        self.user_input = QLineEdit(self.connection_data.get('user', ''))
        layout.addRow(self.user_label, self.user_input)

        # 密码（仅网络数据库）
        self.password_label = QLabel(self.tr('conn_password_label'))
        self.password_input = QLineEdit(self.connection_data.get('password', ''))
        self.password_input.setEchoMode(QLineEdit.Password)
        layout.addRow(self.password_label, self.password_input)

        # 数据库名称/文件路径
        self.database_label = QLabel(self.tr('conn_database_label'))
        self.database_input = QLineEdit(self.connection_data.get('database', ''))
        layout.addRow(self.database_label, self.database_input)
        
        # 文件浏览按钮（仅文件数据库）
        self.browse_label = QLabel(self.tr('conn_browse_file_label'))
        self.browse_btn = QPushButton(self.tr('browse'))
        self.browse_btn.clicked.connect(self.browse_file)
        layout.addRow(self.browse_label, self.browse_btn)

        # 按钮
        buttons = QHBoxLayout()
        ok_btn = QPushButton(self.tr('ok'))
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton(self.tr('cancel'))
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(ok_btn)
        buttons.addWidget(cancel_btn)

        layout.addRow(buttons)
        self.setLayout(layout)
        self.form_layout = layout
        
        # 初始化显示
        self.on_db_type_changed(current_type)

    def on_db_type_changed(self, db_type: str):
        """数据库类型改变时更新表单"""
        is_network_db = db_type in ["MySQL", "StarRocks", "PostgreSQL"]
        is_file_db = db_type in ["SQLite", "DuckDB"]

        # 显示/隐藏网络数据库字段
        self.host_label.setVisible(is_network_db)
        self.host_input.setVisible(is_network_db)
        self.port_label.setVisible(is_network_db)
        self.port_input.setVisible(is_network_db)
        self.user_label.setVisible(is_network_db)
        self.user_input.setVisible(is_network_db)
        self.password_label.setVisible(is_network_db)
        self.password_input.setVisible(is_network_db)

        # 显示/隐藏文件数据库字段
        self.browse_label.setVisible(is_file_db)
        self.browse_btn.setVisible(is_file_db)

        # 更新数据库字段标签和提示
        if is_file_db:
            self.database_label.setText(self.tr('conn_database_path_label'))
            if db_type == "DuckDB":
                self.database_input.setPlaceholderText(self.tr('conn_duckdb_path_placeholder'))
            else:
                self.database_input.setPlaceholderText(self.tr('conn_file_path_placeholder'))
        else:
            self.database_label.setText(self.tr('conn_database_optional_label'))
            self.database_input.setPlaceholderText(self.tr('conn_database_optional_placeholder'))

        # 更新默认端口
        if db_type == "MySQL":
            if not self.connection_data.get('port'):
                self.port_input.setText("3306")
        elif db_type == "StarRocks":
            if not self.connection_data.get('port'):
                self.port_input.setText("9030")
        elif db_type == "PostgreSQL":
            if not self.connection_data.get('port'):
                self.port_input.setText("5432")
    
    def browse_file(self):
        """浏览文件"""
        db_type = self.db_type_combo.currentText()
        if db_type == "SQLite":
            file_path, _ = QFileDialog.getOpenFileName(
                self, self.tr('file_dialog_select_sqlite'), "", self.tr('file_filter_sqlite')
            )
        elif db_type == "DuckDB":
            # 提示用户选择或创建 DuckDB 数据库文件
            file_path, _ = QFileDialog.getSaveFileName(
                self, self.tr('file_dialog_select_duckdb'), "", self.tr('file_filter_duckdb')
            )
        else:
            return
        
        if file_path:
            self.database_input.setText(file_path)

    def get_connection_data(self):
        """获取连接配置数据"""
        db_type = self.db_type_combo.currentText()
        data = {
            'name': self.name_input.text().strip(),
            'db_type': db_type,
            'database': self.database_input.text().strip()
        }

        # 仅网络数据库需要这些字段
        if db_type in ["MySQL", "StarRocks", "PostgreSQL"]:
            # 根据数据库类型设置默认端口
            default_port = 3306
            if db_type == "StarRocks":
                default_port = 9030
            elif db_type == "PostgreSQL":
                default_port = 5432

            data.update({
                'host': self.host_input.text().strip(),
                'port': int(self.port_input.text().strip()) if self.port_input.text().strip().isdigit() else default_port,
                'user': self.user_input.text().strip(),
                'password': self.password_input.text()
            })

        return data


# ==================== 查找替换对话框 ====================
class FindReplaceDialog(QWidget):
    """查找替换对话框 - 参考 Navicat 样式"""
    
    def __init__(self, parent=None, editor=None):
        super().__init__(parent)
        self.editor = editor
        self.last_match_pos = -1
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.find_label = None
        self.replace_label = None
        self.find_next_btn = None
        self.find_prev_btn = None
        self.replace_btn = None
        self.replace_all_btn = None
        self.close_btn = None
        self.init_ui()
        
        # 设置为工具窗口样式
        self.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint)

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key

    def apply_translations(self):
        self.setWindowTitle(self.tr('find_replace_title'))
        if self.find_label:
            self.find_label.setText(self.tr('find_label'))
        if self.replace_label:
            self.replace_label.setText(self.tr('replace_label'))
        if self.case_sensitive_cb:
            self.case_sensitive_cb.setText(self.tr('case_sensitive'))
        if self.whole_word_cb:
            self.whole_word_cb.setText(self.tr('whole_word'))
        if self.find_next_btn:
            self.find_next_btn.setText(self.tr('find_next'))
        if self.find_prev_btn:
            self.find_prev_btn.setText(self.tr('find_previous'))
        if self.replace_btn:
            self.replace_btn.setText(self.tr('replace_btn'))
        if self.replace_all_btn:
            self.replace_all_btn.setText(self.tr('replace_all'))
        if self.close_btn:
            self.close_btn.setText(self.tr('close'))
    
    def init_ui(self):
        self.setWindowTitle(self.tr('find_replace_title'))
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 查找区域
        find_layout = QHBoxLayout()
        self.find_label = QLabel(self.tr('find_label'))
        find_layout.addWidget(self.find_label)
        self.find_input = QLineEdit()
        self.find_input.setMinimumWidth(300)
        self.find_input.returnPressed.connect(self.find_next)
        find_layout.addWidget(self.find_input)
        layout.addLayout(find_layout)
        
        # 替换区域
        replace_layout = QHBoxLayout()
        self.replace_label = QLabel(self.tr('replace_label'))
        replace_layout.addWidget(self.replace_label)
        self.replace_input = QLineEdit()
        self.replace_input.setMinimumWidth(300)
        replace_layout.addWidget(self.replace_input)
        layout.addLayout(replace_layout)
        
        # 选项
        options_layout = QHBoxLayout()
        self.case_sensitive_cb = QCheckBox(self.tr('case_sensitive'))
        self.whole_word_cb = QCheckBox(self.tr('whole_word'))
        options_layout.addWidget(self.case_sensitive_cb)
        options_layout.addWidget(self.whole_word_cb)
        options_layout.addStretch()
        layout.addLayout(options_layout)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        
        self.find_next_btn = QPushButton(self.tr('find_next'))
        self.find_next_btn.clicked.connect(self.find_next)
        button_layout.addWidget(self.find_next_btn)
        
        self.find_prev_btn = QPushButton(self.tr('find_previous'))
        self.find_prev_btn.clicked.connect(self.find_previous)
        button_layout.addWidget(self.find_prev_btn)
        
        self.replace_btn = QPushButton(self.tr('replace_btn'))
        self.replace_btn.clicked.connect(self.replace_current)
        button_layout.addWidget(self.replace_btn)
        
        self.replace_all_btn = QPushButton(self.tr('replace_all'))
        self.replace_all_btn.clicked.connect(self.replace_all)
        button_layout.addWidget(self.replace_all_btn)
        
        self.close_btn = QPushButton(self.tr('close'))
        self.close_btn.clicked.connect(self.close)
        button_layout.addWidget(self.close_btn)
        
        layout.addLayout(button_layout)
        
        # 状态标签
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #666; font-size: 10pt;")
        layout.addWidget(self.status_label)
        
        self.setLayout(layout)
    
    def show_dialog(self):
        """显示对话框并选中编辑器中的文本"""
        # 如果编辑器有选中文本，自动填充到查找框
        if self.editor:
            cursor = self.editor.textCursor()
            if cursor.hasSelection():
                self.find_input.setText(cursor.selectedText())
        
        self.show()
        self.raise_()
        self.activateWindow()
        self.find_input.setFocus()
        self.find_input.selectAll()
    
    def find_next(self):
        """查找下一个"""
        if not self.editor:
            return
        
        search_text = self.find_input.text()
        if not search_text:
            self.status_label.setText(self.tr('msg_enter_search'))
            return
        
        # 设置查找选项
        flags = QTextDocument.FindFlags()
        if self.case_sensitive_cb.isChecked():
            flags |= QTextDocument.FindCaseSensitively
        if self.whole_word_cb.isChecked():
            flags |= QTextDocument.FindWholeWords
        
        # 从当前光标位置开始查找
        cursor = self.editor.textCursor()
        found_cursor = self.editor.document().find(search_text, cursor, flags)
        
        if found_cursor.isNull():
            # 如果没找到，从头开始查找
            found_cursor = self.editor.document().find(search_text, 0, flags)
            if found_cursor.isNull():
                self.status_label.setText(self.tr('msg_not_found', search_text))
                return
            else:
                self.status_label.setText(self.tr('msg_reached_end_restart'))
        else:
            self.status_label.setText("")
        
        # 选中找到的文本
        self.editor.setTextCursor(found_cursor)
        self.highlight_all_matches(search_text, flags)
    
    def find_previous(self):
        """查找上一个"""
        if not self.editor:
            return
        
        search_text = self.find_input.text()
        if not search_text:
            self.status_label.setText(self.tr('msg_enter_search'))
            return
        
        # 设置查找选项
        flags = QTextDocument.FindFlags()
        flags |= QTextDocument.FindBackward
        if self.case_sensitive_cb.isChecked():
            flags |= QTextDocument.FindCaseSensitively
        if self.whole_word_cb.isChecked():
            flags |= QTextDocument.FindWholeWords
        
        # 从当前光标位置开始向前查找
        cursor = self.editor.textCursor()
        found_cursor = self.editor.document().find(search_text, cursor, flags)
        
        if found_cursor.isNull():
            # 如果没找到，从末尾开始查找
            cursor.movePosition(cursor.End)
            found_cursor = self.editor.document().find(search_text, cursor, flags)
            if found_cursor.isNull():
                self.status_label.setText(self.tr('msg_not_found', search_text))
                return
            else:
                self.status_label.setText(self.tr('msg_reached_start_restart'))
        else:
            self.status_label.setText("")
        
        # 选中找到的文本
        self.editor.setTextCursor(found_cursor)
        self.highlight_all_matches(search_text, flags & ~QTextDocument.FindBackward)
    
    def replace_current(self):
        """替换当前选中的文本"""
        if not self.editor:
            return
        
        search_text = self.find_input.text()
        replace_text = self.replace_input.text()
        
        if not search_text:
            self.status_label.setText(self.tr('msg_enter_search'))
            return
        
        cursor = self.editor.textCursor()
        if cursor.hasSelection() and cursor.selectedText() == search_text:
            cursor.insertText(replace_text)
            self.status_label.setText(self.tr('msg_replaced_one'))
            # 查找下一个
            self.find_next()
        else:
            self.status_label.setText(self.tr('msg_select_to_replace'))
    
    def replace_all(self):
        """替换所有匹配项"""
        if not self.editor:
            return
        
        search_text = self.find_input.text()
        replace_text = self.replace_input.text()
        
        if not search_text:
            self.status_label.setText(self.tr('msg_enter_search'))
            return
        
        # 设置查找选项
        flags = QTextDocument.FindFlags()
        if self.case_sensitive_cb.isChecked():
            flags |= QTextDocument.FindCaseSensitively
        if self.whole_word_cb.isChecked():
            flags |= QTextDocument.FindWholeWords
        
        # 从文档开头开始替换
        cursor = self.editor.textCursor()
        cursor.beginEditBlock()
        
        count = 0
        search_cursor = self.editor.document().find(search_text, 0, flags)
        
        while not search_cursor.isNull():
            search_cursor.insertText(replace_text)
            count += 1
            search_cursor = self.editor.document().find(search_text, search_cursor, flags)
        
        cursor.endEditBlock()
        
        if count > 0:
            self.status_label.setText(self.tr('msg_replaced_n', count))
        else:
            self.status_label.setText(self.tr('msg_not_found', search_text))
    
    def highlight_all_matches(self, search_text, flags):
        """高亮显示所有匹配项"""
        if not self.editor:
            return
        
        # 清除之前的高亮
        extra_selections = []
        
        # 保持当前行高亮
        if not self.editor.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            line_color = QColor(232, 242, 254)
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            selection.cursor = self.editor.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        
        # 高亮所有匹配项
        cursor = self.editor.document().find(search_text, 0, flags)
        while not cursor.isNull():
            selection = QTextEdit.ExtraSelection()
            selection.format.setBackground(QColor(255, 255, 0, 100))  # 黄色高亮
            selection.cursor = cursor
            extra_selections.append(selection)
            cursor = self.editor.document().find(search_text, cursor, flags)
        
        self.editor.setExtraSelections(extra_selections)


# ==================== 管理常用片段对话框 ====================
class ManageSnippetsDialog(QDialog):
    """管理常用片段对话框"""
    
    def __init__(self, parent=None, config_manager=None):
        super().__init__(parent)
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.config_manager = config_manager
        self.snippet_table = None
        self.add_btn = None
        self.delete_btn = None
        self.close_btn = None
        self.init_ui()
        self.load_snippets()

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key
    
    def init_ui(self):
        self.setWindowTitle(self.tr('snippets_manage_title'))
        self.setModal(True)
        self.resize(700, 500)
        
        layout = QVBoxLayout()
        
        # 片段列表
        list_layout = QHBoxLayout()
        
        self.snippet_table = QTableWidget()
        self.snippet_table.setColumnCount(4)
        self.snippet_table.setHorizontalHeaderLabels([
            self.tr('snippet_col_name'),
            self.tr('snippet_col_content'),
            self.tr('snippet_col_description'),
            self.tr('snippet_col_category'),
        ])
        self.snippet_table.horizontalHeader().setStretchLastSection(False)
        self.snippet_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.snippet_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.snippet_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.snippet_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        list_layout.addWidget(self.snippet_table)
        
        # 右侧按钮
        btn_layout = QVBoxLayout()

        self.add_btn = QPushButton("➕ " + self.tr('add'))
        self.add_btn.clicked.connect(self.add_snippet)
        btn_layout.addWidget(self.add_btn)

        self.edit_btn = QPushButton("✏ " + self.tr('edit'))
        self.edit_btn.clicked.connect(self.edit_snippet)
        btn_layout.addWidget(self.edit_btn)

        self.delete_btn = QPushButton("🗑 " + self.tr('delete'))
        self.delete_btn.clicked.connect(self.delete_snippet)
        btn_layout.addWidget(self.delete_btn)
        
        btn_layout.addStretch()
        
        list_layout.addLayout(btn_layout)
        layout.addLayout(list_layout)
        
        # 关闭按钮
        self.close_btn = QPushButton(self.tr('close'))
        self.close_btn.clicked.connect(self.accept)
        layout.addWidget(self.close_btn)
        
        self.setLayout(layout)

    def apply_translations(self):
        self.setWindowTitle(self.tr('snippets_manage_title'))
        if self.snippet_table:
            self.snippet_table.setHorizontalHeaderLabels([
                self.tr('snippet_col_name'),
                self.tr('snippet_col_content'),
                self.tr('snippet_col_description'),
                self.tr('snippet_col_category'),
            ])
        if self.add_btn:
            self.add_btn.setText("➕ " + self.tr('add'))
        if self.edit_btn:
            self.edit_btn.setText("✏ " + self.tr('edit'))
        if self.delete_btn:
            self.delete_btn.setText("🗑 " + self.tr('delete'))
        if self.close_btn:
            self.close_btn.setText(self.tr('close'))
    
    def load_snippets(self):
        """加载片段列表"""
        snippets = self.config_manager.get_all_snippets()
        
        self.snippet_table.setRowCount(len(snippets))
        for row, snippet in enumerate(snippets):
            self.snippet_table.setItem(row, 0, QTableWidgetItem(snippet['snippet_name']))
            self.snippet_table.setItem(row, 1, QTableWidgetItem(snippet['snippet_content']))
            self.snippet_table.setItem(row, 2, QTableWidgetItem(snippet['description'] or ''))
            self.snippet_table.setItem(row, 3, QTableWidgetItem(snippet['category']))
            
            # 存储 ID 用于删除
            self.snippet_table.item(row, 0).setData(Qt.UserRole, snippet['id'])
    
    def add_snippet(self):
        """添加新片段"""
        dialog = AddSnippetDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            success = self.config_manager.add_snippet(
                data['name'], data['content'], data['description'], data['category']
            )
            if success:
                self.load_snippets()
                if self.main_window and hasattr(self.main_window, 'status_bar') and self.main_window.status_bar:
                    self.main_window.status_bar.showMessage(self.tr('msg_snippet_added'))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_snippet_add_failed'))
    
    def delete_snippet(self):
        """删除选中的片段"""
        current_row = self.snippet_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_snippet_to_delete'))
            return
        
        snippet_id = self.snippet_table.item(current_row, 0).data(Qt.UserRole)
        snippet_name = self.snippet_table.item(current_row, 0).text()
        
        reply = QMessageBox.question(
            self, self.tr('dialog_confirm'),
            self.tr('msg_confirm_delete_snippet', snippet_name),
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            success = self.config_manager.delete_snippet(snippet_id)
            if success:
                self.load_snippets()
                if self.main_window and hasattr(self.main_window, 'status_bar') and self.main_window.status_bar:
                    self.main_window.status_bar.showMessage(self.tr('msg_snippet_deleted'))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_snippet_delete_failed'))

    def edit_snippet(self):
        """编辑选中的片段"""
        current_row = self.snippet_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_snippet_to_edit'))
            return

        snippet_id = self.snippet_table.item(current_row, 0).data(Qt.UserRole)
        snippet_name = self.snippet_table.item(current_row, 0).text()
        snippet_content = self.snippet_table.item(current_row, 1).text()
        snippet_description = self.snippet_table.item(current_row, 2).text()
        snippet_category = self.snippet_table.item(current_row, 3).text()

        dialog = AddSnippetDialog(self, snippet_id=snippet_id)
        dialog.set_data(snippet_name, snippet_content, snippet_description, snippet_category)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            success = self.config_manager.update_snippet(
                snippet_id, data['name'], data['content'], data['description'], data['category']
            )
            if success:
                self.load_snippets()
                if self.main_window and hasattr(self.main_window, 'status_bar') and self.main_window.status_bar:
                    self.main_window.status_bar.showMessage(self.tr('msg_snippet_updated'))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_snippet_update_failed'))


class AddSnippetDialog(QDialog):
    """添加/编辑片段对话框"""

    def __init__(self, parent=None, snippet_id=None):
        super().__init__(parent)
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.snippet_id = snippet_id
        self.init_ui()

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key

    def init_ui(self):
        if self.snippet_id is None:
            self.setWindowTitle(self.tr('snippet_add_title'))
        else:
            self.setWindowTitle(self.tr('snippet_edit_title'))
        self.setModal(True)
        self.resize(500, 300)

        layout = QFormLayout()

        self.name_input = QLineEdit()
        layout.addRow(self.tr('snippet_name_label'), self.name_input)

        self.content_input = QTextEdit()
        self.content_input.setMaximumHeight(100)
        layout.addRow(self.tr('snippet_content_label'), self.content_input)

        self.description_input = QLineEdit()
        layout.addRow(self.tr('snippet_description_label'), self.description_input)

        self.category_combo = QComboBox()
        self.category_combo.addItems(["date", "condition", "general", "function"])
        layout.addRow(self.tr('snippet_category_label'), self.category_combo)

        buttons = QHBoxLayout()
        save_btn = QPushButton(self.tr('save'))
        save_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton(self.tr('cancel'))
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)

        layout.addRow(buttons)
        self.setLayout(layout)

    def set_data(self, name, content, description, category):
        """设置编辑数据"""
        self.name_input.setText(name)
        self.content_input.setPlainText(content)
        self.description_input.setText(description)
        index = self.category_combo.findText(category)
        if index >= 0:
            self.category_combo.setCurrentIndex(index)

    def get_data(self):
        return {
            'id': self.snippet_id,
            'name': self.name_input.text().strip(),
            'content': self.content_input.toPlainText().strip(),
            'description': self.description_input.text().strip(),
            'category': self.category_combo.currentText()
        }


# ==================== 保存 SQL 任务对话框 ====================
class SaveTaskDialog(QDialog):
    """保存/编辑 SQL 任务对话框"""

    def __init__(self, parent=None, sql_content="", default_name="", task_id=None):
        super().__init__(parent)
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.sql_content = sql_content
        self.default_name = default_name
        self.task_id = task_id
        self.init_ui()

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key

    def init_ui(self):
        if self.task_id is None:
            self.setWindowTitle(self.tr('task_save_title'))
        else:
            self.setWindowTitle(self.tr('task_edit_title'))
        self.setModal(True)
        self.resize(500, 300)

        layout = QVBoxLayout()

        # 任务名称
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel(self.tr('task_name_label')))
        self.task_name_input = QLineEdit(self.default_name)
        self.task_name_input.setPlaceholderText(self.tr('task_name_placeholder'))
        name_layout.addWidget(self.task_name_input)
        layout.addLayout(name_layout)

        # 描述（可选）
        layout.addWidget(QLabel(self.tr('task_description_label')))
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(80)
        self.description_input.setPlaceholderText(self.tr('task_description_placeholder'))
        layout.addWidget(self.description_input)

        # SQL 预览
        layout.addWidget(QLabel(self.tr('task_sql_preview_label')))
        self.sql_preview = QTextEdit()
        self.sql_preview.setPlainText(self.sql_content)
        self.sql_preview.setReadOnly(True)
        layout.addWidget(self.sql_preview)

        # 按钮
        buttons = QHBoxLayout()
        save_btn = QPushButton("💾 " + self.tr('save'))
        save_btn.clicked.connect(self.accept)
        save_btn.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; font-weight: bold; padding: 8px; }"
            "QPushButton:hover { background-color: #45a049; }"
        )
        cancel_btn = QPushButton(self.tr('cancel'))
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        buttons.addStretch()

        layout.addLayout(buttons)
        self.setLayout(layout)

    def set_data(self, task_name, sql_content, description, connection_name=None):
        """设置编辑数据"""
        self.task_name_input.setText(task_name)
        self.sql_content = sql_content
        self.sql_preview.setPlainText(sql_content)
        self.description_input.setPlainText(description or '')

    def get_task_data(self):
        """获取任务数据"""
        task_name = self.task_name_input.text().strip()

        # 如果没有输入任务名，使用 SQL 第一行
        if not task_name:
            first_line = self.sql_content.split('\n')[0].strip()
            # 移除注释符号
            if first_line.startswith('--'):
                first_line = first_line[2:].strip()
            # 限制长度
            task_name = first_line[:50] if len(first_line) > 50 else first_line
            if not task_name:
                task_name = self.tr('task_unnamed')

        return {
            'id': self.task_id,
            'task_name': task_name,
            'description': self.description_input.toPlainText().strip(),
            'sql_content': self.sql_preview.toPlainText()
        }


# ==================== 管理 SQL 任务对话框 ====================
class ManageTasksDialog(QDialog):
    """管理 SQL 任务对话框"""

    def __init__(self, parent=None, config_manager=None):
        super().__init__(parent)
        self.main_window = parent if hasattr(parent, 'tr') else None
        self.config_manager = config_manager
        self.task_table = None
        self.delete_btn = None
        self.load_btn = None
        self.edit_btn = None
        self.close_btn = None
        self.init_ui()
        self.load_tasks()

    def tr(self, key, *args):
        if self.main_window:
            return self.main_window.tr(key, *args)
        return key

    def init_ui(self):
        self.setWindowTitle(self.tr('tasks_manage_title'))
        self.setModal(True)
        self.resize(800, 500)

        layout = QVBoxLayout()

        # 任务列表
        self.task_table = QTableWidget()
        self.task_table.setColumnCount(5)
        self.task_table.setHorizontalHeaderLabels([
            self.tr('task_col_name'),
            self.tr('task_col_description'),
            self.tr('task_col_connection'),
            self.tr('task_col_updated'),
            'ID',  # 隐藏列，用于存储任务ID
        ])
        self.task_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.task_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.task_table)

        # 按钮
        btn_layout = QHBoxLayout()

        self.load_btn = QPushButton("📋 " + self.tr('task_btn_load'))
        self.load_btn.clicked.connect(self.load_selected_task)
        self.load_btn.setEnabled(False)
        btn_layout.addWidget(self.load_btn)

        self.edit_btn = QPushButton("✏ " + self.tr('task_btn_edit'))
        self.edit_btn.clicked.connect(self.edit_task)
        self.edit_btn.setEnabled(False)
        btn_layout.addWidget(self.edit_btn)

        self.delete_btn = QPushButton("🗑️ " + self.tr('task_btn_delete'))
        self.delete_btn.clicked.connect(self.delete_task)
        self.delete_btn.setEnabled(False)
        btn_layout.addWidget(self.delete_btn)

        btn_layout.addStretch()

        self.close_btn = QPushButton(self.tr('close'))
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

        # 选择变化时更新按钮状态
        self.task_table.itemSelectionChanged.connect(self.on_selection_changed)

    def on_selection_changed(self):
        """选择变化时更新按钮状态"""
        has_selection = len(self.task_table.selectedItems()) > 0
        self.load_btn.setEnabled(has_selection)
        self.edit_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)

    def load_tasks(self):
        """加载任务列表"""
        tasks = self.config_manager.get_all_sql_tasks()

        self.task_table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            # 任务名称
            name_item = QTableWidgetItem(task['task_name'])
            self.task_table.setItem(row, 0, name_item)

            # 描述
            desc_item = QTableWidgetItem(task.get('description', '')[:100])
            self.task_table.setItem(row, 1, desc_item)

            # 连接名称
            conn_item = QTableWidgetItem(task.get('connection_name', ''))
            self.task_table.setItem(row, 2, conn_item)

            # 更新时间
            updated_item = QTableWidgetItem(task.get('updated_at', ''))
            self.task_table.setItem(row, 3, updated_item)

            # 任务 ID（隐藏列）
            id_item = QTableWidgetItem(str(task['id']))
            self.task_table.setItem(row, 4, id_item)

        # 隐藏 ID 列
        self.task_table.setColumnHidden(4, True)

    def load_selected_task(self):
        """加载选中的任务"""
        selected_rows = set(item.row() for item in self.task_table.selectedItems())
        if not selected_rows:
            return

        row = list(selected_rows)[0]
        task_name = self.task_table.item(row, 0).text()

        # 获取任务内容
        task_data = self.config_manager.get_sql_task(task_name)
        if task_data:
            # 关闭对话框并让主窗口处理加载
            self.task_to_load = task_data
            self.accept()

    def delete_task(self):
        """删除任务"""
        selected_rows = set(item.row() for item in self.task_table.selectedItems())
        if not selected_rows:
            return

        reply = QMessageBox.question(
            self, self.tr('confirm_delete_title'),
            self.tr('confirm_delete_task', len(selected_rows)),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            for row in selected_rows:
                task_name = self.task_table.item(row, 0).text()
                self.config_manager.delete_sql_task(task_name)

            # 重新加载
            self.load_tasks()
            self.load_btn.setEnabled(False)
            self.edit_btn.setEnabled(False)
            self.delete_btn.setEnabled(False)

    def edit_task(self):
        """编辑选中的任务"""
        selected_rows = set(item.row() for item in self.task_table.selectedItems())
        if not selected_rows:
            return

        row = list(selected_rows)[0]
        task_id = int(self.task_table.item(row, 4).text())
        task_name = self.task_table.item(row, 0).text()

        # 获取任务内容
        task_data = self.config_manager.get_sql_task(task_name)
        if task_data:
            dialog = SaveTaskDialog(self, task_id=task_id)
            dialog.set_data(
                task_data['task_name'],
                task_data['sql_content'],
                task_data.get('description', ''),
                task_data.get('connection_name')
            )
            if dialog.exec_() == QDialog.Accepted:
                data = dialog.get_task_data()
                success = self.config_manager.update_sql_task(
                    task_id,
                    data['task_name'],
                    data['sql_content'],
                    data['description'],
                    task_data.get('connection_name')
                )
                if success:
                    self.load_tasks()
                else:
                    QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_task_update_failed'))


# ==================== 结果集标签页 ====================
class ResultTab(QWidget):
    """单个结果集标签页"""

    def __init__(self, sql: str, columns: list, rows: list, table_name: str = "", main_window=None):
        super().__init__()
        self.sql = sql
        self.table_name = table_name
        self.main_window = main_window
        self.table_input = None
        self.table = None
        self.count_label = None
        self.init_ui(columns, rows)

    def tr(self, key, *args):
        if self.main_window and hasattr(self.main_window, 'tr'):
            return self.main_window.tr(key, *args)
        return key

    def init_ui(self, columns: list, rows: list):
        layout = QVBoxLayout()

        # 工具栏
        toolbar = QHBoxLayout()

        # 表名输入
        toolbar.addWidget(QLabel(self.tr('result_target_table_label')))
        self.table_input = QLineEdit(self.table_name)
        toolbar.addWidget(self.table_input)

        # 导出按钮
        export_btn = QPushButton(self.tr('result_export_current'))
        export_btn.clicked.connect(self.export_current)
        toolbar.addWidget(export_btn)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        # 结果表格 - SQLiteStudio 风格
        self.table = QTableWidget()
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(rows))

        # 设置选择模式 - 支持选择单元格
        self.table.setSelectionBehavior(QTableWidget.SelectItems)  # 选择单元格
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)  # 支持多选（Ctrl/Shift）
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)  # 启用右键菜单
        self.table.customContextMenuRequested.connect(self.show_context_menu)

        # 设置表格样式 - SQLiteStudio 简洁风格
        self.table.setShowGrid(True)  # 显示网格线
        self.table.setAlternatingRowColors(False)  # 不使用交替行颜色
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #d0d0d0;
                border: 1px solid #a0a0a0;
            }
            QTableWidget::item {
                padding: 3px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #b8b8b8;
                color: #333333;
            }
        """)

        # 填充数据
        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                # 使用自定义的 NumericTableWidgetItem 支持数值排序
                item = NumericTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                
                # NULL 值特殊显示 - 灰色斜体 + 浅灰背景
                if value is None:
                    item.setForeground(QColor("#999999"))
                    item.setBackground(QColor("#f5f5f5"))
                    font = item.font()
                    font.setItalic(True)
                    item.setFont(font)
                
                self.table.setItem(row_idx, col_idx, item)

        # 调整列宽 - 允许用户手动调整
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)  # 允许用户调整列宽
        header.setStretchLastSection(True)  # 最后一列拉伸
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        
        # 设置行头
        self.table.verticalHeader().setDefaultSectionSize(28)  # 行高
        self.table.verticalHeader().setVisible(True)  # 显示行号
        
        # 启用排序功能
        self.table.setSortingEnabled(True)
        
        # 启用水平和垂直滚动条
        self.table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)

        layout.addWidget(self.table)

        # 行数显示
        self.count_label = QLabel(self.tr('result_total_rows', len(rows)))
        self.count_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.count_label)

        self.setLayout(layout)

    def export_current(self):
        """导出当前结果集"""
        table_name = self.table_input.text().strip()
        if not table_name:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_enter_target_table'))
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, self.tr('dialog_export_sql'), f"{table_name}.sql", self.tr('file_filter_sql')
        )

        if not file_path:
            return

        try:
            # 获取表格数据
            columns = [self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())]
            rows = []
            for row in range(self.table.rowCount()):
                row_data = []
                for col in range(self.table.columnCount()):
                    value = self.table.item(row, col).text()
                    # 处理 NULL
                    row_data.append(None if value == "NULL" else value)
                rows.append(tuple(row_data))

            # 生成 INSERT SQL
            generator = InsertSQLGenerator(table_name, columns)
            sql = generator.generate_insert_sql(rows)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(f"-- Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"-- SQL: {self.sql}\n\n")
                f.write(sql)

            if self.main_window and hasattr(self.main_window, 'status_bar') and self.main_window.status_bar:
                self.main_window.status_bar.showMessage(self.tr('msg_export_success', file_path, len(rows)))

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_export_failed', str(e)))

    def show_context_menu(self, pos):
        """显示右键菜单"""
        selected_items = self.table.selectedItems()
        if not selected_items:
            return

        menu = QMenu(self)

        # 复制为制表符分隔（TSV）
        copy_tsv_action = QAction(self.tr('result_copy_tsv'), self)
        copy_tsv_action.triggered.connect(lambda: self.copy_selected('tsv'))
        menu.addAction(copy_tsv_action)

        # 复制为 CSV 格式
        copy_csv_action = QAction(self.tr('result_copy_csv'), self)
        copy_csv_action.triggered.connect(lambda: self.copy_selected('csv'))
        menu.addAction(copy_csv_action)

        # 复制为 Markdown 表格
        copy_md_action = QAction(self.tr('result_copy_markdown'), self)
        copy_md_action.triggered.connect(lambda: self.copy_selected('markdown'))
        menu.addAction(copy_md_action)

        # 复制为纯文本（无格式）
        copy_text_action = QAction(self.tr('result_copy_text'), self)
        copy_text_action.triggered.connect(lambda: self.copy_selected('text'))
        menu.addAction(copy_text_action)

        menu.exec_(self.table.mapToGlobal(pos))

    def copy_selected(self, format_type='tsv'):
        """复制选中的内容"""
        from PyQt5.QtWidgets import QApplication

        selected = self.table.selectedRanges()
        if not selected:
            return

        clipboard = QApplication.clipboard()
        result_lines = []

        for range_item in selected:
            # 获取选中的行列范围
            start_row = range_item.topRow()
            end_row = range_item.bottomRow()
            start_col = range_item.leftColumn()
            end_col = range_item.rightColumn()

            for row in range(start_row, end_row + 1):
                row_values = []
                for col in range(start_col, end_col + 1):
                    item = self.table.item(row, col)
                    value = item.text() if item else ""

                    # 根据格式处理
                    if format_type == 'csv':
                        # CSV 格式：如果有逗号、引号或换行，需要用引号包裹
                        if ',' in value or '"' in value or '\n' in value:
                            value = '"' + value.replace('"', '""') + '"'
                        row_values.append(value)
                    elif format_type == 'markdown':
                        # Markdown 表格
                        row_values.append(value)
                    elif format_type == 'text':
                        # 纯文本：用空格分隔
                        row_values.append(value)
                    else:  # tsv
                        # TSV 格式：制表符分隔
                        row_values.append(value)

                if format_type == 'tsv':
                    result_lines.append('\t'.join(row_values))
                elif format_type == 'csv':
                    result_lines.append(','.join(row_values))
                elif format_type == 'text':
                    result_lines.append(' '.join(row_values))
                elif format_type == 'markdown':
                    result_lines.append('| ' + ' | '.join(row_values) + ' |')

        # Markdown 格式需要添加表头分隔线
        if format_type == 'markdown' and result_lines:
            # 计算列数（取第一行）
            col_count = result_lines[0].count('|') - 1
            separator = '|' + '|'.join(['---'] * col_count) + '|'
            result_lines.insert(1, separator)

        clipboard.setText('\n'.join(result_lines))

        # 复制成功，用户可以通过粘贴验证
        # 不再显示状态栏提示，因为 ResultTab 没有状态栏引用


# ==================== 导出工作线程 ====================
class QueryWorker(QThread):
    """查询执行工作线程"""
    progress = pyqtSignal(str)
    result_ready = pyqtSignal(list, str, str, int)  # [(columns, rows, table_name, sql, exec_time_ms, row_count), ...], combined_sql, error, total_time_ms
    finished = pyqtSignal()

    def __init__(self, connector, sql_list, tr=None):
        super().__init__()
        self.connector = connector
        self.sql_list = sql_list  # [(sql, table_name), ...]
        self._tr = tr
        self._is_running = True

    def tr(self, key, *args):
        if callable(self._tr):
            return self._tr(key, *args)
        return key

    def stop(self):
        """停止执行"""
        self._is_running = False
        # 不使用 terminate()，让它自然结束

    def is_stopped(self):
        """检查是否已停止"""
        return not self._is_running

    def run(self):
        import time
        try:
            results = []
            combined_sql = []
            total_start_time = time.time()

            for idx, (sql, table_name) in enumerate(self.sql_list):
                if not self._is_running:
                    self.result_ready.emit([], '', self.tr('worker_cancelled'), 0)
                    return

                try:
                    self.progress.emit(self.tr('worker_executing_n_of_m', idx + 1, len(self.sql_list)))

                    start_time = time.time()
                    executor = SQLExecutor(self.connector)

                    if not self._is_running:
                        self.result_ready.emit([], '', self.tr('worker_cancelled'), 0)
                        return

                    success, message = executor.execute(sql)
                    execution_time_ms = int((time.time() - start_time) * 1000)

                    if not self._is_running:
                        self.result_ready.emit([], '', self.tr('worker_cancelled'), 0)
                        return

                    if not success:
                        error_msg = f"SQL {idx + 1} failed:\n\n{message}\n\nSQL:\n{sql}"
                        self.result_ready.emit([], sql, error_msg, execution_time_ms)
                        return

                    columns = executor.fetch_columns()
                    rows = executor.fetch_all()
                    row_count = len(rows) if rows else 0

                    # 关闭游标，释放资源
                    executor.reset()

                    sql_upper = sql.strip().upper()
                    is_dml = any(sql_upper.startswith(op) for op in ['INSERT', 'UPDATE', 'DELETE', 'REPLACE', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE'])

                    if is_dml and not columns:
                        import re
                        # Try to extract affected rows from executor's rowcount
                        match = re.search(r'(\d+)', message)
                        affected_rows = match.group(1) if match else '0'
                        row_count = int(affected_rows)

                        columns = [
                            self.tr('worker_col_op_type'),
                            self.tr('worker_col_affected_rows'),
                            self.tr('worker_col_status'),
                            self.tr('worker_col_exec_time'),
                        ]
                        op_type = sql_upper.split()[0]
                        from datetime import datetime
                        exec_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        rows = [(op_type, affected_rows, self.tr('worker_status_success'), exec_time)]
                        self.progress.emit(self.tr('worker_sql_success', idx + 1, affected_rows))
                    else:
                        self.progress.emit(self.tr('worker_query_complete', idx + 1, row_count))

                    results.append((columns, rows, table_name, sql, execution_time_ms, row_count))
                    combined_sql.append(sql)

                except Exception as e:
                    execution_time_ms = int((time.time() - start_time) * 1000) if 'start_time' in locals() else 0
                    error_msg = f"SQL {idx + 1} error:\n\n{str(e)}\n\nSQL:\n{sql}"
                    self.result_ready.emit([], sql, error_msg, execution_time_ms)
                    return

            total_time_ms = int((time.time() - total_start_time) * 1000)
            self.result_ready.emit(results, "\n".join(combined_sql), "", total_time_ms)
        finally:
            self.finished.emit()


# ==================== 主窗口 ====================
class MainWindow(QMainWindow):
    """主窗口 - Navicat 风格"""

    def __init__(self):
        super().__init__()
        self.language_manager = LanguageManager()
        self.config_manager = ConfigManager()  # SQLite 配置管理器
        self.connections = {}  # {name: config}
        self.current_connector = None
        self.active_connectors = {}  # {name: connector} - 支持多连接
        self.last_selected_database_by_connection = {}
        self.ai_generator = None
        self.find_replace_dialog = None  # 查找替换对话框
        self.language_actions = {}
        self.left_title_label = None
        self.search_input = None

        # 初始化图标
        self.init_icons()

        self.init_ui()
        self.load_connections()
        self.load_snippets()
        self.load_tasks()
        self.init_ai_generator()

    def tr(self, key, *args):
        return self.language_manager.tr(key, *args)

    @staticmethod
    def _mnemonic(text: str, letter: str) -> str:
        return f"{text}(&{letter})"

    def change_language(self, language_code: str):
        if self.language_manager.set_language(language_code):
            self.apply_translations()

    def apply_translations(self):
        self.setWindowTitle(self.tr('app_title'))

        if hasattr(self, 'status_bar') and self.status_bar:
            self.status_bar.showMessage(self.tr('status_ready'))

        if self.left_title_label:
            self.left_title_label.setText(self.tr('left_panel_title'))

        if self.search_input:
            self.search_input.setPlaceholderText(self.tr('search_placeholder'))

        if hasattr(self, 'left_add_btn') and self.left_add_btn:
            self.left_add_btn.setText("+ " + self.tr('menu_new_connection'))
            self.left_add_btn.setToolTip(self.tr('new_connection_tooltip'))

        if hasattr(self, 'left_refresh_btn') and self.left_refresh_btn:
            self.left_refresh_btn.setToolTip(self.tr('refresh_tooltip'))

        if hasattr(self, 'toolbar_new_conn_action'):
            self.toolbar_new_conn_action.setText(self.tr('menu_new_connection'))
            self.toolbar_new_conn_action.setToolTip(self.tr('new_connection_tooltip'))

        if hasattr(self, 'toolbar_edit_conn_action'):
            self.toolbar_edit_conn_action.setText(self.tr('menu_edit_connection'))

        if hasattr(self, 'toolbar_delete_conn_action'):
            self.toolbar_delete_conn_action.setText(self.tr('menu_delete_connection'))

        if hasattr(self, 'refresh_action') and self.refresh_action:
            self.refresh_action.setText(self.tr('menu_refresh'))

        if hasattr(self, 'export_all_action') and self.export_all_action:
            self.export_all_action.setText(self.tr('menu_export_all'))

        if hasattr(self, 'load_file_action') and self.load_file_action:
            self.load_file_action.setText(self.tr('menu_load_file'))
            self.load_file_action.setToolTip(self.tr('toolbar_load_file_tooltip'))

        if hasattr(self, 'toolbar_cross_db_action') and self.toolbar_cross_db_action:
            self.toolbar_cross_db_action.setText(self.tr('menu_cross_db_transfer'))
            self.toolbar_cross_db_action.setToolTip(self.tr('toolbar_cross_db_tooltip'))

        if hasattr(self, 'toolbar_ai_config_action') and self.toolbar_ai_config_action:
            self.toolbar_ai_config_action.setText(self.tr('menu_ai_config'))

        if not self.active_connectors and hasattr(self, 'connection_status') and self.connection_status:
            self.connection_status.setText(self.tr('status_not_connected'))

        if self.find_replace_dialog:
            self.find_replace_dialog.apply_translations()

        if hasattr(self, 'query_tabs') and self.query_tabs:
            for i in range(self.query_tabs.count()):
                widget = self.query_tabs.widget(i)
                if isinstance(widget, QueryTab):
                    widget.apply_translations()
                    if getattr(widget, 'auto_title', False) and getattr(widget, 'title_index', None):
                        self.query_tabs.setTabText(i, self.tr('query_tab_title', widget.title_index))

        self.create_menu_bar()

        if hasattr(self, 'query_window_label') and self.query_window_label:
            self.query_window_label.setText(self.tr('query_window') + ":")
        if hasattr(self, 'new_query_btn') and self.new_query_btn:
            self.new_query_btn.setText(self.tr('new_query'))
        if hasattr(self, 'result_label') and self.result_label:
            self.result_label.setText(self.tr('result_tabs') + ":")

        if hasattr(self, 'ai_title_label') and self.ai_title_label:
            self.ai_title_label.setText(self.tr('ai_assistant_title'))
        if hasattr(self, 'ai_history_label') and self.ai_history_label:
            self.ai_history_label.setText(self.tr('ai_chat_history'))
        if hasattr(self, 'ai_history') and self.ai_history:
            self.ai_history.setPlaceholderText(self.tr('ai_history_empty'))
        if hasattr(self, 'ai_input_label') and self.ai_input_label:
            self.ai_input_label.setText(self.tr('ai_input_label'))
        if hasattr(self, 'ai_input') and self.ai_input:
            self.ai_input.setPlaceholderText(self.tr('ai_input_placeholder'))
        if hasattr(self, 'ai_clear_btn') and self.ai_clear_btn:
            self.ai_clear_btn.setText(self.tr('clear'))
        if hasattr(self, 'ai_generate_btn') and self.ai_generate_btn:
            self.ai_generate_btn.setText(self.tr('ai_generate_sql'))

    def escape_identifier(self, name: str, connector=None) -> str:
        """
        转义 SQL 标识符（表名、列名等）
        根据数据库类型使用不同的引号：
        - MySQL, StarRocks: 反引号 `
        - PostgreSQL, DuckDB, SQLite: 双引号 "

        Args:
            name: 标识符名称
            connector: 数据库连接器（可选）

        Returns:
            转义后的标识符
        """
        # 检测数据库类型
        db_type = None
        if connector and hasattr(connector, 'get_database_type'):
            db_type = connector.get_database_type()
        elif hasattr(self, 'current_connector') and self.current_connector and hasattr(self.current_connector, 'get_database_type'):
            db_type = self.current_connector.get_database_type()

        # PostgreSQL, DuckDB, SQLite 使用双引号
        uses_double_quotes = db_type in ['PostgreSQL', 'DuckDB', 'SQLite']

        if uses_double_quotes:
            # 检查是否已经用双引号包裹
            if name.startswith('"') and name.endswith('"'):
                return name
            # 转义双引号
            escaped = name.replace('"', '""')
            return f'"{escaped}"'
        else:
            # MySQL, StarRocks 使用反引号
            if name.startswith('`') and name.endswith('`'):
                return name
            # 转义反引号
            escaped = name.replace('`', '``')
            return f"`{escaped}`"

    def init_icons(self):
        """初始化图标 - SQLiteStudio 风格"""
        from PyQt5.QtGui import QPixmap, QPainter, QBrush, QPen, QPainterPath, QPolygonF
        from PyQt5.QtCore import QPointF
        
        # 创建数据库图标 (圆柱体)
        def create_database_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(150)))
            
            # 绘制圆柱体
            # 顶部椭圆
            painter.drawEllipse(2, 2, size-4, size//3)
            # 中间矩形
            painter.drawRect(2, 2 + size//6, size-4, size//2)
            # 底部椭圆
            painter.drawEllipse(2, 2 + size//2, size-4, size//3)
            
            painter.end()
            return QIcon(pixmap)
        
        # 创建表格图标 (网格)
        def create_table_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(180)))
            
            # 绘制表格边框
            painter.drawRect(2, 2, size-4, size-4)
            # 绘制横线
            painter.drawLine(2, 2 + (size-4)//3, size-2, 2 + (size-4)//3)
            painter.drawLine(2, 2 + 2*(size-4)//3, size-2, 2 + 2*(size-4)//3)
            # 绘制竖线
            painter.drawLine(2 + (size-4)//2, 2, 2 + (size-4)//2, size-2)
            
            painter.end()
            return QIcon(pixmap)
        
        # 创建视图图标 (眼睛)
        def create_view_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(150)))
            
            # 绘制眼睛外轮廓
            path = QPainterPath()
            path.moveTo(2, size//2)
            path.quadTo(size//2, 2, size-2, size//2)
            path.quadTo(size//2, size-2, 2, size//2)
            painter.drawPath(path)
            
            # 绘制瞳孔
            painter.setBrush(QBrush(QColor(color)))
            painter.drawEllipse(size//2-2, size//2-2, 4, 4)
            
            painter.end()
            return QIcon(pixmap)
        
        # 创建列图标 (钥匙)
        def create_column_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(150)))
            
            # 绘制列图标 (简单的矩形+点)
            painter.drawRect(4, 2, size-8, size-4)
            painter.setBrush(QBrush(QColor(color)))
            painter.drawEllipse(size//2-2, size//2-2, 4, 4)
            
            painter.end()
            return QIcon(pixmap)
        
        # 创建连接图标 (插头)
        def create_connection_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(150)))
            
            # 绘制服务器图标
            painter.drawRect(3, 3, size-6, size//3)
            painter.drawRect(3, 3 + size//3 + 1, size-6, size//3)
            painter.drawRect(3, 3 + 2*(size//3 + 1), size-6, size//3)
            
            # 绘制指示灯
            painter.setBrush(QBrush(QColor("#4CAF50")))
            painter.drawEllipse(5, 5, 3, 3)
            
            painter.end()
            return QIcon(pixmap)
        
        # 数据库 - 深灰
        self.icon_database = create_database_icon("#606060")
        # 系统数据库 - 灰色
        self.icon_database_sys = create_database_icon("#9E9E9E")
        # 表 - 绿色
        self.icon_table = create_table_icon("#4CAF50")
        # 视图 - 橙色
        self.icon_view = create_view_icon("#FF9800")
        # 字段 - 紫色
        self.icon_column = create_column_icon("#9C27B0")
        # 连接 - 深灰
        self.icon_connection = create_connection_icon("#505050")
        
        # 设置窗口图标
        try:
            icon_path = get_resource_path('icon.ico')
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception as e:
            # 图标加载失败时使用默认图标,不中断程序
            print(f"Warning: Failed to load window icon: {e}")


    def init_ui(self):
        self.setWindowTitle(self.tr('app_title'))
        self.resize(1400, 900)
        
        # 应用 SQLiteStudio 风格样式表
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f0f0f0;
            }
            QToolBar {
                background-color: #f0f0f0;
                border-bottom: 1px solid #c0c0c0;
                spacing: 2px;
                padding: 2px;
            }
            QToolBar QToolButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 2px;
                padding: 3px 6px;
                margin: 1px;
                font-size: 12px;
            }
            QToolBar QToolButton:hover {
                background-color: #e0e0e0;
                border: 1px solid #b0b0b0;
            }
            QToolBar QToolButton:pressed {
                background-color: #c8c8c8;
            }
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #b0b0b0;
                font-size: 12px;
            }
            QTreeWidget::item {
                padding: 2px 0px;
            }
            QTreeWidget::item:hover {
                background-color: #e8f0fe;
            }
            QTreeWidget::item:selected {
                background-color: #3399ff;
                color: #ffffff;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #d0d0d0;
                border: 1px solid #b0b0b0;
                font-size: 12px;
            }
            QTableWidget::item {
                padding: 2px 4px;
            }
            QTableWidget::item:selected {
                background-color: #3399ff;
                color: #ffffff;
            }
            QHeaderView::section {
                background-color: #e8e8e8;
                padding: 4px 6px;
                border: none;
                border-right: 1px solid #c0c0c0;
                border-bottom: 1px solid #c0c0c0;
                font-weight: bold;
                font-size: 12px;
                color: #333333;
            }
            QTabWidget::pane {
                border: 1px solid #b0b0b0;
                background-color: #ffffff;
            }
            QTabBar::tab {
                background-color: #e0e0e0;
                border: 1px solid #b0b0b0;
                border-bottom: none;
                padding: 5px 12px;
                margin-right: 1px;
                font-size: 12px;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
            }
            QTabBar::tab:hover:!selected {
                background-color: #d0d0d0;
            }
            QPushButton {
                background-color: #e0e0e0;
                color: #333333;
                border: 1px solid #a0a0a0;
                border-radius: 2px;
                padding: 3px 10px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #d0d0d0;
                border-color: #808080;
            }
            QPushButton:pressed {
                background-color: #c0c0c0;
            }
            QPushButton:disabled {
                background-color: #e8e8e8;
                color: #999999;
            }
            QLineEdit, QTextEdit, QPlainTextEdit {
                background-color: #ffffff;
                border: 1px solid #b0b0b0;
                padding: 3px;
                font-size: 12px;
            }
            QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
                border: 1px solid #3399ff;
            }
            QStatusBar {
                background-color: #e8e8e8;
                color: #333333;
                border-top: 1px solid #c0c0c0;
                font-size: 11px;
            }
            QLabel {
                font-size: 12px;
            }
            QComboBox {
                font-size: 12px;
                padding: 2px 4px;
                border: 1px solid #b0b0b0;
                background-color: #ffffff;
            }
            QGroupBox {
                font-size: 12px;
                border: 1px solid #b0b0b0;
                border-radius: 2px;
                margin-top: 6px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 3px;
            }
            QSplitter::handle {
                background-color: #d0d0d0;
            }
            QSplitter::handle:horizontal {
                width: 3px;
            }
            QSplitter::handle:vertical {
                height: 3px;
            }
        """)
        
        icon_path = get_resource_path('icon.ico')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        # 创建菜单栏
        self.create_menu_bar()

        # 中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # 工具栏
        toolbar = QToolBar()
        toolbar.setMovable(False)

        self.toolbar_new_conn_action = QAction(self.tr('menu_new_connection'), self)
        self.toolbar_new_conn_action.setToolTip(self.tr('new_connection_tooltip'))
        self.toolbar_new_conn_action.triggered.connect(self.new_connection)
        toolbar.addAction(self.toolbar_new_conn_action)

        self.toolbar_edit_conn_action = QAction(self.tr('menu_edit_connection'), self)
        self.toolbar_edit_conn_action.triggered.connect(self.edit_connection)
        toolbar.addAction(self.toolbar_edit_conn_action)

        self.toolbar_delete_conn_action = QAction(self.tr('menu_delete_connection'), self)
        self.toolbar_delete_conn_action.triggered.connect(self.delete_connection)
        toolbar.addAction(self.toolbar_delete_conn_action)

        toolbar.addSeparator()

        self.refresh_action = QAction(self.tr('menu_refresh'), self)
        self.refresh_action.triggered.connect(self.refresh_connections)
        toolbar.addAction(self.refresh_action)

        toolbar.addSeparator()

        self.export_all_action = QAction(self.tr('menu_export_all'), self)
        self.export_all_action.triggered.connect(self.export_all_results)
        self.export_all_action.setEnabled(False)
        toolbar.addAction(self.export_all_action)
        
        toolbar.addSeparator()
        
        # 加载文件（DuckDB）
        self.load_file_action = QAction(self.tr('menu_load_file'), self)
        self.load_file_action.triggered.connect(self.load_file_to_duckdb)
        self.load_file_action.setEnabled(False)
        self.load_file_action.setToolTip(self.tr('toolbar_load_file_tooltip'))
        toolbar.addAction(self.load_file_action)
        
        toolbar.addSeparator()
        
        # 跨库传输
        self.toolbar_cross_db_action = QAction(self.tr('menu_cross_db_transfer'), self)
        self.toolbar_cross_db_action.triggered.connect(self.open_cross_db_transfer)
        self.toolbar_cross_db_action.setToolTip(self.tr('toolbar_cross_db_tooltip'))
        toolbar.addAction(self.toolbar_cross_db_action)
        
        toolbar.addSeparator()
        
        # AI 配置
        self.toolbar_ai_config_action = QAction(self.tr('menu_ai_config'), self)
        self.toolbar_ai_config_action.triggered.connect(self.open_ai_config)
        toolbar.addAction(self.toolbar_ai_config_action)

        self.addToolBar(toolbar)

        # 分割器（三栏布局）
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：连接列表
        left_panel = self.create_left_panel()
        splitter.addWidget(left_panel)

        # 中间：SQL 编辑和结果区
        middle_panel = self.create_middle_panel()
        splitter.addWidget(middle_panel)
        
        # 右侧：AI 对话面板
        right_panel = self.create_ai_panel()
        splitter.addWidget(right_panel)

        # 设置分割比例 (1:4:1.5)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 1)

        main_layout.addWidget(splitter)

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(self.tr('status_ready'))
        self.apply_translations()

    def create_menu_bar(self):
        """创建菜单栏 - 参考 DBeaver 和 Navicat"""
        menubar = self.menuBar()
        menubar.clear()
        self.language_actions = {}
        
        # ==================== 文件菜单 ====================
        file_menu = menubar.addMenu(self._mnemonic(self.tr('menu_file'), 'F'))
        
        new_query_action = QAction(self._mnemonic(self.tr('menu_new_query_window'), 'Q'), self)
        new_query_action.setShortcut(QKeySequence("Ctrl+T"))
        new_query_action.triggered.connect(self.new_query_tab)
        file_menu.addAction(new_query_action)
        
        file_menu.addSeparator()
        
        new_conn_action = QAction(self._mnemonic(self.tr('menu_new_connection'), 'N'), self)
        new_conn_action.setShortcut(QKeySequence("Ctrl+N"))
        new_conn_action.triggered.connect(self.new_connection)
        file_menu.addAction(new_conn_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction(self._mnemonic(self.tr('menu_exit'), 'X'), self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # ==================== 编辑菜单 ====================
        edit_menu = menubar.addMenu(self._mnemonic(self.tr('menu_edit'), 'E'))
        
        # 查找替换
        find_action = QAction(self._mnemonic(self.tr('menu_find'), 'F'), self)
        find_action.setShortcut(QKeySequence("Ctrl+F"))
        find_action.triggered.connect(self.show_find_replace)
        edit_menu.addAction(find_action)
        
        replace_action = QAction(self._mnemonic(self.tr('menu_replace'), 'R'), self)
        replace_action.setShortcut(QKeySequence("Ctrl+H"))
        replace_action.triggered.connect(self.show_find_replace)
        edit_menu.addAction(replace_action)
        
        edit_menu.addSeparator()
        
        copy_action = QAction(self._mnemonic(self.tr('menu_copy'), 'C'), self)
        copy_action.setShortcut(QKeySequence.Copy)
        copy_action.triggered.connect(lambda: self.sql_editor.copy())
        edit_menu.addAction(copy_action)
        
        paste_action = QAction(self._mnemonic(self.tr('menu_paste'), 'P'), self)
        paste_action.setShortcut(QKeySequence.Paste)
        paste_action.triggered.connect(lambda: self.sql_editor.paste())
        edit_menu.addAction(paste_action)
        
        edit_menu.addSeparator()
        
        select_all_action = QAction(self._mnemonic(self.tr('menu_select_all'), 'A'), self)
        select_all_action.setShortcut(QKeySequence.SelectAll)
        select_all_action.triggered.connect(lambda: self.sql_editor.selectAll())
        edit_menu.addAction(select_all_action)
        
        # ==================== 查询菜单 ====================
        query_menu = menubar.addMenu(self._mnemonic(self.tr('menu_query'), 'Q'))
        
        execute_action = QAction(self._mnemonic(self.tr('menu_execute_query'), 'E'), self)
        execute_action.setShortcut(QKeySequence("F5"))
        execute_action.triggered.connect(self.execute_queries)
        query_menu.addAction(execute_action)
        
        query_menu.addSeparator()
        
        save_task_action = QAction(self._mnemonic(self.tr('menu_save_as_task'), 'S'), self)
        save_task_action.setShortcut(QKeySequence("Ctrl+S"))
        save_task_action.triggered.connect(self.save_sql_task)
        query_menu.addAction(save_task_action)
        
        query_menu.addSeparator()
        
        export_results_action = QAction(self._mnemonic(self.tr('menu_export_all'), 'X'), self)
        export_results_action.triggered.connect(self.export_all_results)
        query_menu.addAction(export_results_action)
        
        # ==================== 数据库菜单 ====================
        database_menu = menubar.addMenu(self._mnemonic(self.tr('menu_database'), 'D'))
        
        # 连接管理子菜单
        conn_submenu = database_menu.addMenu(self._mnemonic(self.tr('menu_connection_management'), 'C'))
        
        new_conn_action2 = QAction(self._mnemonic(self.tr('menu_new_connection'), 'N'), self)
        new_conn_action2.triggered.connect(self.new_connection)
        conn_submenu.addAction(new_conn_action2)
        
        edit_conn_action = QAction(self._mnemonic(self.tr('menu_edit_connection'), 'E'), self)
        edit_conn_action.triggered.connect(self.edit_connection)
        conn_submenu.addAction(edit_conn_action)
        
        delete_conn_action = QAction(self._mnemonic(self.tr('menu_delete_connection'), 'D'), self)
        delete_conn_action.triggered.connect(self.delete_connection)
        conn_submenu.addAction(delete_conn_action)
        
        conn_submenu.addSeparator()
        
        refresh_conn_action = QAction(self._mnemonic(self.tr('menu_refresh'), 'R'), self)
        refresh_conn_action.setShortcut(QKeySequence("Ctrl+R"))
        refresh_conn_action.triggered.connect(self.refresh_connections)
        conn_submenu.addAction(refresh_conn_action)
        
        database_menu.addSeparator()
        
        # 文件导入
        import_file_action = QAction(self._mnemonic(self.tr('menu_import_file'), 'I'), self)
        import_file_action.triggered.connect(self.open_file_import)
        database_menu.addAction(import_file_action)
        
        # 跨库传输
        cross_db_action = QAction(self._mnemonic(self.tr('menu_cross_db_transfer'), 'T'), self)
        cross_db_action.triggered.connect(self.open_cross_db_transfer)
        database_menu.addAction(cross_db_action)
        
        # ==================== 工具菜单 ====================
        tools_menu = menubar.addMenu(self._mnemonic(self.tr('menu_tools'), 'T'))
        
        # 片段管理
        snippet_action = QAction(self._mnemonic(self.tr('menu_snippet_manager'), 'S'), self)
        snippet_action.triggered.connect(self.manage_snippets)
        tools_menu.addAction(snippet_action)
        
        tools_menu.addSeparator()
        
        # AI 配置
        ai_config_action = QAction(self._mnemonic(self.tr('menu_ai_config'), 'A'), self)
        ai_config_action.triggered.connect(self.open_ai_config)
        tools_menu.addAction(ai_config_action)

        tools_menu.addSeparator()

        language_menu = tools_menu.addMenu(self.tr('language'))
        for code, label in self.language_manager.get_available_languages():
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(code == self.language_manager.get_language())
            action.triggered.connect(lambda checked, c=code: self.change_language(c))
            language_menu.addAction(action)
            self.language_actions[code] = action
        
        # ==================== 帮助菜单 ====================
        help_menu = menubar.addMenu(self._mnemonic(self.tr('menu_help'), 'H'))
        
        about_action = QAction(self._mnemonic(self.tr('menu_about'), 'A'), self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def create_left_panel(self):
        """创建左侧连接列表面板 - SQLiteStudio 风格"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题栏 - SQLiteStudio 风格紧凑标题
        title_bar = QWidget()
        title_bar.setStyleSheet("background-color: #e8e8e8; border-bottom: 1px solid #b0b0b0;")
        title_bar.setFixedHeight(24)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(6, 2, 6, 2)
        title_layout.setSpacing(4)

        self.left_title_label = QLabel(self.tr('left_panel_title'))
        self.left_title_label.setStyleSheet("font-size: 12px; font-weight: bold; color: #333333; background: transparent; border: none;")
        title_layout.addWidget(self.left_title_label)
        title_layout.addStretch()
        layout.addWidget(title_bar)

        # 搜索栏 - 紧凑
        search_bar = QWidget()
        search_layout = QHBoxLayout(search_bar)
        search_layout.setContentsMargins(4, 3, 4, 3)
        search_layout.setSpacing(4)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(self.tr('search_placeholder'))
        self.search_input.setFixedHeight(22)
        self.search_input.setStyleSheet("font-size: 11px; padding: 1px 4px;")
        search_layout.addWidget(self.search_input)
        layout.addWidget(search_bar)

        # 连接树形列表
        self.conn_tree = QTreeWidget()
        self.conn_tree.setHeaderHidden(True)
        self.conn_tree.setColumnCount(1)
        self.conn_tree.itemDoubleClicked.connect(self.on_tree_item_double_clicked)
        self.conn_tree.itemClicked.connect(self.on_tree_item_clicked)
        self.conn_tree.itemExpanded.connect(self.on_tree_item_expanded)
        self.conn_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.conn_tree.customContextMenuRequested.connect(self.show_context_menu)
        self.conn_tree.setAnimated(True)
        self.conn_tree.setIndentation(16)
        self.conn_tree.setRootIsDecorated(True)
        layout.addWidget(self.conn_tree)

        # 底部操作按钮 - 紧凑
        btn_bar = QWidget()
        btn_bar.setStyleSheet("background-color: #e8e8e8; border-top: 1px solid #b0b0b0;")
        btn_layout = QHBoxLayout(btn_bar)
        btn_layout.setContentsMargins(4, 2, 4, 2)
        btn_layout.setSpacing(4)
        
        self.left_add_btn = QPushButton("+ " + self.tr('menu_new_connection'))
        self.left_add_btn.setToolTip(self.tr('new_connection_tooltip'))
        self.left_add_btn.setFixedHeight(22)
        self.left_add_btn.setStyleSheet("font-size: 11px; padding: 1px 6px;")
        self.left_add_btn.clicked.connect(self.new_connection)
        btn_layout.addWidget(self.left_add_btn)

        self.left_refresh_btn = QPushButton("R")
        self.left_refresh_btn.setToolTip(self.tr('refresh_tooltip'))
        self.left_refresh_btn.setFixedWidth(28)
        self.left_refresh_btn.setFixedHeight(22)
        self.left_refresh_btn.setStyleSheet("font-size: 11px; padding: 1px;")
        self.left_refresh_btn.clicked.connect(self.refresh_connections)
        btn_layout.addWidget(self.left_refresh_btn)

        layout.addWidget(btn_bar)

        return panel

    def create_middle_panel(self):
        """创建中间 SQL 编辑和结果区"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 连接状态显示 - 紧凑
        self.connection_status = QLabel(self.tr('status_not_connected'))
        self.connection_status.setFixedHeight(22)
        self.connection_status.setStyleSheet(
            "QLabel { background-color: #fff3cd; color: #856404; padding: 2px 6px; font-size: 11px; border-bottom: 1px solid #c0c0c0; }"
        )
        layout.addWidget(self.connection_status)
        
        # 查询标签页容器
        query_tabs_container = QWidget()
        query_tabs_layout = QVBoxLayout(query_tabs_container)
        query_tabs_layout.setContentsMargins(0, 0, 0, 0)
        query_tabs_layout.setSpacing(0)
        
        # 标签页工具栏 - 紧凑
        tabs_toolbar = QHBoxLayout()
        tabs_toolbar.setContentsMargins(4, 2, 4, 2)
        self.query_window_label = QLabel(self.tr('query_window') + ":")
        self.query_window_label.setStyleSheet("font-size: 11px; font-weight: bold;")
        tabs_toolbar.addWidget(self.query_window_label)
        
        self.new_query_btn = QPushButton("+ " + self.tr('new_query'))
        self.new_query_btn.clicked.connect(self.new_query_tab)
        self.new_query_btn.setFixedHeight(20)
        self.new_query_btn.setStyleSheet("font-size: 11px; padding: 1px 6px;")
        tabs_toolbar.addWidget(self.new_query_btn)
        tabs_toolbar.addStretch()
        query_tabs_layout.addLayout(tabs_toolbar)
        
        # 查询标签页
        self.query_tabs = QTabWidget()
        self.query_tabs.setTabsClosable(True)
        self.query_tabs.tabCloseRequested.connect(self.close_query_tab)
        self.query_tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.query_tabs.customContextMenuRequested.connect(self.show_query_tab_context_menu)
        self.query_tabs.currentChanged.connect(self.on_query_tab_changed)
        query_tabs_layout.addWidget(self.query_tabs)
        
        # 创建垂直分割器，分隔查询标签页和结果区域
        sql_result_splitter = QSplitter(Qt.Vertical)
        sql_result_splitter.addWidget(query_tabs_container)
        
        # 结果区域 - 必须在创建查询标签页之前初始化
        result_widget = QWidget()
        result_layout = QVBoxLayout(result_widget)
        result_layout.setContentsMargins(0, 0, 0, 0)
        
        self.result_label = QLabel(self.tr('result_tabs') + ":")
        result_layout.addWidget(self.result_label)

        self.result_tabs = QTabWidget()
        self.result_tabs.setTabsClosable(True)
        self.result_tabs.tabCloseRequested.connect(self.close_tab)
        result_layout.addWidget(self.result_tabs)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setVisible(False)
        result_layout.addWidget(self.progress_bar)
        
        sql_result_splitter.addWidget(result_widget)
        
        # 设置初始比例 (查询区域:结果区域 = 2:3)
        sql_result_splitter.setStretchFactor(0, 2)
        sql_result_splitter.setStretchFactor(1, 3)
        
        # 现在创建第一个查询标签页
        self.new_query_tab()
        
        # 保存旧的 SQL 编辑器引用（用于兼容性）
        self.sql_editor = self.get_current_query_tab().sql_editor if self.query_tabs.count() > 0 else None
        
        layout.addWidget(sql_result_splitter)

        return panel
    
    def create_ai_panel(self):
        """创建右侧 AI 对话面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 标题区域 - SQLiteStudio 风格紧凑标题
        title_bar = QWidget()
        title_bar.setStyleSheet("background-color: #e8e8e8; border-bottom: 1px solid #b0b0b0;")
        title_bar.setFixedHeight(24)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(6, 2, 6, 2)

        self.ai_title_label = QLabel(self.tr('ai_assistant_title'))
        self.ai_title_label.setStyleSheet("font-weight: bold; font-size: 12px; color: #333333; background: transparent; border: none;")

        title_layout.addWidget(self.ai_title_label)
        title_layout.addStretch()
        layout.addWidget(title_bar)
        
        # 内容区域
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(4)

        # 对话历史区域
        self.ai_history_label = QLabel(self.tr('ai_chat_history'))
        self.ai_history_label.setStyleSheet("font-weight: bold; font-size: 11px; color: #333333;")
        content_layout.addWidget(self.ai_history_label)

        self.ai_history = QTextEdit()
        self.ai_history.setReadOnly(True)
        self.ai_history.setPlaceholderText(self.tr('ai_history_empty'))
        self.ai_history.setStyleSheet("font-size: 11px;")
        content_layout.addWidget(self.ai_history, 1)

        # 输入区域
        self.ai_input_label = QLabel(self.tr('ai_input_label'))
        self.ai_input_label.setStyleSheet("font-weight: bold; font-size: 11px; color: #333333;")
        content_layout.addWidget(self.ai_input_label)

        # 多行输入框
        self.ai_input = QTextEdit()
        self.ai_input.setPlaceholderText(self.tr('ai_input_placeholder'))
        self.ai_input.setMinimumHeight(50)
        self.ai_input.setMaximumHeight(70)
        self.ai_input.setStyleSheet("font-size: 11px;")
        content_layout.addWidget(self.ai_input)

        # 按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(4)

        # 清空按钮
        self.ai_clear_btn = QPushButton(self.tr('clear'))
        self.ai_clear_btn.clicked.connect(self.clear_ai_history)
        self.ai_clear_btn.setFixedHeight(24)
        self.ai_clear_btn.setStyleSheet("font-size: 11px;")
        btn_layout.addWidget(self.ai_clear_btn)

        # 生成按钮
        self.ai_generate_btn = QPushButton(self.tr('ai_generate_sql'))
        self.ai_generate_btn.clicked.connect(self.generate_sql_from_ai)
        self.ai_generate_btn.setFixedHeight(24)
        self.ai_generate_btn.setStyleSheet("font-size: 11px;")
        btn_layout.addWidget(self.ai_generate_btn, 1)
        
        content_layout.addLayout(btn_layout)
        layout.addWidget(content, 1)
        
        return panel

    # ==================== 连接管理 ====================

    def new_connection(self):
        """新建连接"""
        dialog = ConnectionDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_connection_data()
            if not data['name']:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_enter_connection_name'))
                return

            # 保存到 SQLite 数据库
            if self.config_manager.save_connection(data):
                self.connections[data['name']] = data
                self.refresh_connections()
                self.status_bar.showMessage(self.tr('msg_connection_saved_status', data['name']))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_save_connection_failed'))

    def edit_connection(self):
        """编辑连接"""
        current_item = self.conn_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_connection_to_edit'))
            return
        
        data = current_item.data(0, Qt.UserRole)
        if not data or data.get('type') != 'connection':
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_connection'))
            return
        
        name = data['name']
        if name not in self.connections:
            return

        dialog = ConnectionDialog(self, self.connections[name])
        if dialog.exec_() == QDialog.Accepted:
            new_data = dialog.get_connection_data()
            old_name = name
            new_name = new_data['name']

            # 如果名称改变，需要删除旧连接
            if old_name != new_name:
                self.config_manager.delete_connection(old_name)
                if old_name in self.connections:
                    del self.connections[old_name]
            
            # 保存新连接到 SQLite
            if self.config_manager.save_connection(new_data):
                self.connections[new_name] = new_data
                self.refresh_connections()
                
                # 如果当前连接的是被编辑的连接，需要重新连接
                if self.current_connector:
                    self.status_bar.showMessage(self.tr('msg_connection_updated_reconnect'))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_save_connection_failed'))

    def delete_connection(self):
        """删除连接"""
        current_item = self.conn_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_connection_to_delete'))
            return
        
        data = current_item.data(0, Qt.UserRole)
        if not data or data.get('type') != 'connection':
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_select_connection'))
            return
        
        name = data['name']
        reply = QMessageBox.question(
            self, self.tr('dialog_confirm'), self.tr('msg_confirm_delete', name),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 检查是否是当前连接
            is_current = False
            if self.current_connector:
                current_name = None
                # 获取当前连接名称
                root = self.conn_tree.invisibleRootItem()
                for i in range(root.childCount()):
                    child = root.child(i)
                    if child.text(0).startswith("✓ "):
                        child_data = child.data(0, Qt.UserRole)
                        if child_data:
                            current_name = child_data['name']
                            break
                
                if current_name == name:
                    is_current = True
            
            # 从 SQLite 数据库删除
            if self.config_manager.delete_connection(name):
                if name in self.connections:
                    del self.connections[name]
                
                # 如果删除的是当前连接，先断开
                if is_current and self.current_connector:
                    self.current_connector.disconnect()
                    self.current_connector = None
                    # 执行按钮现在在查询标签页中
                    if hasattr(self, 'load_file_action'):
                        self.load_file_action.setEnabled(False)
                
                self.refresh_connections()
                self.status_bar.showMessage(self.tr('msg_connection_deleted_status', name))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_delete_connection_failed'))

    def refresh_connections(self):
        """刷新连接列表"""
        self.conn_tree.clear()
        for name, config in self.connections.items():
            item = QTreeWidgetItem(self.conn_tree)
            
            # 设置连接图标
            item.setIcon(0, self.icon_connection)
            
            # 显示名称（不再使用 emoji）
            item.setText(0, name)
            item.setData(0, Qt.UserRole, {'type': 'connection', 'name': name})
            
            # 设置连接节点样式
            font = item.font(0)
            font.setBold(False)
            item.setFont(0, font)
            
            # 添加占位符子节点，表示可以展开（但不显示文本）
            placeholder = QTreeWidgetItem(item)
            placeholder.setHidden(True)  # 隐藏占位符，避免显示空白行
            placeholder.setData(0, Qt.UserRole, {'type': 'placeholder'})

    def _activate_connection_for_item(self, item):
        """根据树节点自动激活对应的连接，确保多连接切换时 current_connector 正确"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        # 从节点数据中提取连接名
        connection_name = None
        if data.get('type') == 'connection':
            connection_name = data.get('name')
        else:
            connection_name = data.get('connection')

        if not connection_name or connection_name not in self.active_connectors:
            return

        connector = self.active_connectors[connection_name]
        # 如果已经是当前连接，无需切换
        if self.current_connector == connector:
            return

        self.current_connector = connector

        # 更新查询标签页的连接信息
        current_query_tab = self.get_current_query_tab()
        if current_query_tab:
            current_query_tab.connection_name = connection_name
            current_query_tab.update_connection_status(self._build_connection_status_text(connection_name))

        # 更新状态栏
        self._sync_connection_status_ui(connection_name)
        self.status_bar.showMessage(self.tr('msg_connected_to_name', connection_name))

    def on_tree_item_clicked(self, item, column):
        """单击树节点 - 展开时加载数据库对象或列"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        # 自动激活对应的连接
        self._activate_connection_for_item(item)

        # 如果是连接节点且被展开，加载数据库对象
        if data.get('type') == 'connection' and item.isExpanded():
            # 检查是否已加载（没有占位符）
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'placeholder':
                    self.load_database_objects(item, data['name'])

        # 如果是表节点，检查是否有列占位符
        elif data.get('type') == 'table':
            connection_name = data.get('connection')
            db_name = data.get('database')
            if connection_name and db_name:
                self.last_selected_database_by_connection[connection_name] = db_name
            if not item.isExpanded():
                item.setExpanded(True)
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'column_placeholder':
                    self.load_table_columns(item, data.get('name', ''), data.get('connection'), data.get('database'))

        # 如果是视图节点，检查是否有列占位符
        elif data.get('type') == 'view':
            connection_name = data.get('connection')
            db_name = data.get('database')
            if connection_name and db_name:
                self.last_selected_database_by_connection[connection_name] = db_name
            if not item.isExpanded():
                item.setExpanded(True)
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'column_placeholder':
                    self.load_table_columns(item, data.get('name', ''), data.get('connection'), data.get('database'))

        elif data.get('type') == 'database':
            if not item.isExpanded():
                item.setExpanded(True)
            db_name = data.get('name')
            connection_name = data.get('connection')
            if connection_name and db_name:
                self.last_selected_database_by_connection[connection_name] = db_name

    def on_tree_item_expanded(self, item):
        """树节点展开事件 - 展开时加载下一级元素"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        item_type = data.get('type')

        if item_type == 'connection':
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'placeholder':
                    self.load_database_objects(item, data.get('name'))
            return

        if item_type == 'database':
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'placeholder':
                    self.load_database_objects_for_db(item, data)
            return

        if item_type in ['table', 'view']:
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'column_placeholder':
                    self.load_table_columns(item, data.get('name', ''), data.get('connection'), data.get('database'))
    
    def on_tree_item_double_clicked(self, item, column):
        """双击树节点 - 连接数据库、加载数据库对象或插入对象名"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        # 自动激活对应的连接
        self._activate_connection_for_item(item)
        
        if data.get('type') == 'connection':
            # 双击连接节点 - 连接到数据库并自动展开
            self.connect_to_database(item)
            # 连接成功后自动展开
            item.setExpanded(True)
        elif data.get('type') == 'database':
            # 双击数据库节点 - 展开并触发加载表/视图
            item.setExpanded(not item.isExpanded())
        elif data.get('type') in ['table', 'view']:
            # 双击表或视图 - 展开并加载字段信息
            # 如果已展开，则折叠；如果未展开，则展开并加载列
            if not item.isExpanded():
                item.setExpanded(True)
                # 强制触发列加载
                if item.childCount() > 0:
                    first_child_data = item.child(0).data(0, Qt.UserRole)
                    if first_child_data and first_child_data.get('type') == 'column_placeholder':
                        self.load_table_columns(item, data.get('name', ''), data.get('connection'), data.get('database'))
            else:
                item.setExpanded(False)
        elif data.get('type') in ['function', 'procedure']:
            # 双击函数或存储过程 - 插入对象名
            object_name = item.text(0)
            cursor = self.sql_editor.textCursor()
            cursor.insertText(object_name)
            self.sql_editor.setFocus()
    
    def connect_to_database(self, item):
        """连接到数据库"""
        data = item.data(0, Qt.UserRole)
        if not data or data.get('type') != 'connection':
            return
        
        name = data['name']
        if name not in self.connections:
            return

        config = self.connections[name]

        try:
            # 检查是否已经连接
            if name in self.active_connectors:
                self.status_bar.showMessage(self.tr('msg_connection_already_active', name))
                return
            
            # 创建新连接（不断开其他连接，支持多连接）
            connector = None
            
            # 根据数据库类型建立新连接
            db_type = config.get('db_type', 'MySQL')

            if db_type == 'MySQL':
                connector = MySQLConnector(
                    config['host'],
                    config['port'],
                    config['user'],
                    config['password'],
                    config.get('database', '')  # 允许为空
                )
                success, message = connector.connect()
            elif db_type == 'StarRocks':
                connector = StarRocksConnector(
                    config['host'],
                    config['port'],
                    config['user'],
                    config['password'],
                    config.get('database', '')  # 允许为空
                )
                success, message = connector.connect()
            elif db_type == 'PostgreSQL':
                connector = PostgreSQLConnector(
                    config['host'],
                    config['port'],
                    config['user'],
                    config['password'],
                    config.get('database', '')  # 允许为空
                )
                success, message = connector.connect()
            elif db_type == 'SQLite':
                connector = SQLiteConnector(config['database'])
                success, message = connector.connect()
            elif db_type == 'DuckDB':
                database_path = config['database']
                # 检查是否直接连接到 CSV/Parquet 文件（会导致文件锁定）
                if database_path and database_path.endswith(('.csv', '.parquet')):
                    # 使用内存数据库避免文件锁定
                    connector = DuckDBConnector(':memory:')
                    success, message = connector.connect()

                    if success:
                        # 自动加载文件为视图
                        import os
                        file_name = os.path.splitext(os.path.basename(database_path))[0]
                        if database_path.endswith('.csv'):
                            success_load, msg_load = connector.load_csv(database_path, file_name)
                        elif database_path.endswith('.parquet'):
                            success_load, msg_load = connector.load_parquet(database_path, file_name)
                        else:
                            success_load, msg_load = False, "不支持的文件格式"

                        if not success_load:
                            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_file_load_failed', msg_load))
                            success = False
                            message = msg_load
                        else:
                            message = self.tr('status_connected_memory_db', file_name)
                else:
                    connector = DuckDBConnector(database_path)
                    success, message = connector.connect()
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_unsupported_db_type', db_type))
                return

            if success:
                # 添加到活动连接列表（支持多连接）
                self.active_connectors[name] = connector
                # 设置为当前连接（用于单连接操作）
                self.current_connector = connector
                
                # 更新连接标记
                root = self.conn_tree.invisibleRootItem()
                for i in range(root.childCount()):
                    child = root.child(i)
                    child_data = child.data(0, Qt.UserRole)
                    if child_data and child_data.get('name') == name:
                        # 使用 ✓ 标记已连接
                        if not child.text(0).startswith("✓ "):
                            child.setText(0, f"✓ {name}")
                        # 加载数据库对象
                        self.load_database_objects(child, name)
                        child.setExpanded(True)
                        break
                
                # 执行按钮现在在查询标签页中，不需要在这里启用
                
                # 启用加载文件按钮（支持所有数据库类型）
                self.load_file_action.setEnabled(True)
                
                # 根据数据库类型显示不同的连接信息
                if db_type in ['MySQL', 'StarRocks', 'PostgreSQL']:
                    status_text = self.tr('status_connected_to_db', config['database'], config['host'], config['port'])
                    msg_text = self.tr('msg_connection_success', db_type, config['database'])
                else:
                    status_text = self.tr('status_connected_db_type', db_type, Path(config['database']).name)
                    msg_text = self.tr('msg_connection_success', db_type, config['database'])

                # 显示所有活动连接
                active_count = len(self.active_connectors)
                if active_count > 1:
                    # 显示所有活动连接的名称
                    conn_names = ', '.join(self.active_connectors.keys())
                    status_text = self.tr('status_connected_multiple', active_count, conn_names)
                
                self.connection_status.setText(status_text)
                self.connection_status.setStyleSheet(
                    "QLabel { background-color: #d4edda; color: #155724; padding: 5px; border-radius: 3px; font-weight: bold; }"
                )
                self.status_bar.showMessage(self.tr('msg_connected_to_name', name))
                current_query_tab = self.get_current_query_tab()
                if current_query_tab:
                    current_query_tab.connection_name = name
                    current_query_tab.update_connection_status(self._build_connection_status_text(name))
                # 移除弹框提示，状态栏已经显示了连接信息
                # QMessageBox.information(self, "连接成功", msg_text)
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), message)
                self.current_connector = None
                self.connection_status.setText(self.tr('status_not_connected'))
                self.connection_status.setStyleSheet(
                    "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
                )

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_connection_error', str(e)))
            self.current_connector = None
            self.connection_status.setText(self.tr('status_not_connected'))
            self.connection_status.setStyleSheet(
                "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
            )

    # ==================== 数据库对象加载 - 公共方法 ====================

    def _fetch_tables_and_views(self, connector, db_name=None):
        """获取指定数据库（或当前数据库）的表和视图列表。

        Args:
            connector: 数据库连接器
            db_name: 数据库名（可选，MySQL/StarRocks/PG 时用于切换数据库）

        Returns:
            (tables, views): 两个列表，分别为表名和视图名
        """
        connection = connector.get_connection()
        cursor = connection.cursor()

        db_type = "MySQL"
        if hasattr(connector, 'get_database_type'):
            db_type = connector.get_database_type()

        tables = []
        views = []

        try:
            if db_type in ['MySQL', 'StarRocks']:
                if db_name:
                    cursor.execute(f"USE `{db_name}`")
                cursor.execute("SHOW FULL TABLES")
                for row in cursor.fetchall():
                    name = row[0]
                    ttype = row[1] if len(row) > 1 else 'BASE TABLE'
                    if ttype == 'VIEW':
                        views.append(name)
                    else:
                        tables.append(name)
            elif db_type == 'PostgreSQL':
                # Tables
                cursor.execute(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"
                )
                tables = [row[0] for row in cursor.fetchall()]
                # Views
                cursor.execute(
                    "SELECT viewname FROM pg_views "
                    "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"
                )
                views = [row[0] for row in cursor.fetchall()]
            elif db_type == 'SQLite':
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
                tables = [row[0] for row in cursor.fetchall()]
                cursor.execute("SELECT name FROM sqlite_master WHERE type='view'")
                views = [row[0] for row in cursor.fetchall()]
            elif db_type == 'DuckDB':
                try:
                    cursor.execute(
                        "SELECT table_name, table_type FROM information_schema.tables "
                        "WHERE table_schema = 'main' ORDER BY table_name"
                    )
                    for row in cursor.fetchall():
                        if row[1] == 'VIEW':
                            views.append(row[0])
                        else:
                            tables.append(row[0])
                except Exception:
                    cursor.execute("SHOW TABLES")
                    tables = [row[0] for row in cursor.fetchall()]
        finally:
            cursor.close()

        return tables, views

    def _populate_db_objects_tree(self, parent_item, tables, views,
                                  connection_name, db_name=None,
                                  show_categories=True):
        """在树节点下填充表和视图子节点。

        Args:
            parent_item: 父树节点
            tables: 表名列表
            views: 视图名列表
            connection_name: 连接名
            db_name: 数据库名（可选）
            show_categories: True 时创建 "Tables" / "Views" 分类节点
        """
        base_data = {'connection': connection_name}
        if db_name:
            base_data['database'] = db_name

        if show_categories:
            # 创建 Tables 分类节点
            tables_node = QTreeWidgetItem(parent_item)
            tables_node.setText(0, self.tr('tables'))
            tables_node.setIcon(0, self.icon_table)
            tables_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'tables'})

            for name in sorted(tables):
                t_item = QTreeWidgetItem(tables_node)
                t_item.setText(0, name)
                t_item.setIcon(0, self.icon_table)
                t_item.setData(0, Qt.UserRole, {**base_data, 'type': 'table', 'name': name})
                ph = QTreeWidgetItem(t_item)
                ph.setHidden(True)
                ph.setData(0, Qt.UserRole, {'type': 'column_placeholder', 'table': name})

            tables_node.setExpanded(True)

            # 创建 Views 分类节点
            views_node = QTreeWidgetItem(parent_item)
            views_node.setText(0, self.tr('views'))
            views_node.setIcon(0, self.icon_view)
            views_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'views'})

            for name in sorted(views):
                v_item = QTreeWidgetItem(views_node)
                v_item.setText(0, name)
                v_item.setIcon(0, self.icon_view)
                v_item.setData(0, Qt.UserRole, {**base_data, 'type': 'view', 'name': name})
                ph = QTreeWidgetItem(v_item)
                ph.setHidden(True)
                ph.setData(0, Qt.UserRole, {'type': 'column_placeholder', 'table': name})

            if views:
                views_node.setExpanded(True)
        else:
            # Flat mode: tables and views directly under parent
            for name in sorted(tables):
                t_item = QTreeWidgetItem(parent_item)
                t_item.setText(0, name)
                t_item.setIcon(0, self.icon_table)
                t_item.setData(0, Qt.UserRole, {**base_data, 'type': 'table', 'name': name})
                ph = QTreeWidgetItem(t_item)
                ph.setHidden(True)
                ph.setData(0, Qt.UserRole, {'type': 'column_placeholder', 'table': name})

            for name in sorted(views):
                v_item = QTreeWidgetItem(parent_item)
                v_item.setText(0, name)
                v_item.setIcon(0, self.icon_view)
                v_item.setData(0, Qt.UserRole, {**base_data, 'type': 'view', 'name': name})
                ph = QTreeWidgetItem(v_item)
                ph.setHidden(True)
                ph.setData(0, Qt.UserRole, {'type': 'column_placeholder', 'table': name})

        # 将表名/视图名注入到所有查询标签页的自动补全
        self._update_editor_completions(list(tables) + list(views))

    def _update_editor_completions(self, object_names):
        """将表名/视图名注入到所有查询标签页的自动补全"""
        if not hasattr(self, 'query_tabs') or not self.query_tabs:
            return
        for i in range(self.query_tabs.count()):
            tab = self.query_tabs.widget(i)
            if hasattr(tab, 'sql_editor') and hasattr(tab.sql_editor, 'set_extra_completions'):
                tab.sql_editor.set_extra_completions(object_names)

    # ==================== 数据库对象加载 - 入口方法 ====================

    def load_database_objects(self, parent_item, connection_name):
        """加载数据库对象（表、视图等）或数据库列表"""
        parent_item.takeChildren()
        
        if connection_name not in self.active_connectors:
            return
        
        connector = self.active_connectors[connection_name]
        self.current_connector = connector
        
        try:
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(connector, 'get_database_type'):
                db_type = connector.get_database_type()
            
            # 检查是否指定了数据库
            config = self.connections.get(connection_name, {})
            database = config.get('database', '')

            # 如果没有指定数据库（网络数据库），显示所有数据库列表
            if not database and db_type in ['MySQL', 'StarRocks', 'PostgreSQL']:
                connection = connector.get_connection()
                cursor = connection.cursor()
                self.load_databases_list(parent_item, cursor, connection_name, db_type)
                cursor.close()
                return

            # 使用公共方法获取表和视图
            tables, views = self._fetch_tables_and_views(connector)

            # SQLite/DuckDB 直连场景使用 flat 模式（无分类）
            self._populate_db_objects_tree(
                parent_item, tables, views, connection_name,
                db_name=database or None, show_categories=False
            )
            
            total = len(tables) + len(views)
            if total == 0:
                empty_item = QTreeWidgetItem(parent_item)
                empty_item.setText(0, self.tr('tree_no_tables_or_views'))
                empty_item.setForeground(0, QColor("#999999"))
                self.status_bar.showMessage(self.tr('msg_database_empty_use_load_file'))
            else:
                self.status_bar.showMessage(self.tr('msg_loaded_tables_views', total))
            
            parent_item.setExpanded(True)
            
        except Exception as e:
            error_item = QTreeWidgetItem(parent_item)
            error_item.setText(0, self.tr('tree_load_failed', str(e)))
            error_item.setForeground(0, QColor("#d32f2f"))
            self.status_bar.showMessage(self.tr('msg_load_db_objects_failed', str(e)))
    
    def load_table_columns(self, table_item, table_name, connection_name=None, database_name=None):
        """加载表的列信息"""
        table_item.takeChildren()  # 清除占位符
        
        data = table_item.data(0, Qt.UserRole) or {}
        resolved_connection_name = connection_name or data.get('connection')
        resolved_database_name = database_name or data.get('database')

        connector = None
        if resolved_connection_name and resolved_connection_name in self.active_connectors:
            connector = self.active_connectors[resolved_connection_name]
        else:
            connector = self.current_connector

        if not connector:
            return

        self.current_connector = connector
        
        try:
            connection = connector.get_connection()
            cursor = connection.cursor()

            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(connector, 'get_database_type'):
                db_type = connector.get_database_type()

            # 根据数据库类型执行切换数据库操作
            if db_type in ['MySQL', 'StarRocks'] and resolved_database_name:
                cursor.execute(f"USE `{resolved_database_name}`")
            elif db_type == 'PostgreSQL' and resolved_database_name:
                cursor.execute(f"SET search_path TO {resolved_database_name}")

            # 获取当前数据库名（用于正确的表引用）
            current_db = None
            if db_type in ['MySQL', 'StarRocks']:
                try:
                    cursor.execute("SELECT DATABASE()")
                    result = cursor.fetchone()
                    if result and result[0]:
                        current_db = result[0]
                except:
                    pass
            elif db_type == 'PostgreSQL':
                try:
                    cursor.execute("SELECT current_database()")
                    result = cursor.fetchone()
                    if result and result[0]:
                        current_db = result[0]
                except:
                    pass
            
            # 根据数据库类型获取列信息
            columns = []
            if db_type in ['MySQL', 'StarRocks']:
                # 使用完整的表名引用（如果有当前数据库）
                if current_db:
                    cursor.execute(f"SHOW COLUMNS FROM `{current_db}`.`{table_name}`")
                else:
                    cursor.execute(f"SHOW COLUMNS FROM `{table_name}`")
                columns = cursor.fetchall()
                for col in columns:
                    col_item = QTreeWidgetItem(table_item)
                    col_name = col[0]
                    col_type = col[1]
                    col_item.setText(0, f"{col_name} ({col_type})")
                    col_item.setIcon(0, self.icon_column)
                    col_item.setData(0, Qt.UserRole, {'type': 'column', 'name': col_name})
            elif db_type == 'PostgreSQL':
                # PostgreSQL 使用 information_schema
                cursor.execute("""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_name = %s
                    ORDER BY ordinal_position
                """, (table_name,))
                columns = cursor.fetchall()
                for col in columns:
                    col_item = QTreeWidgetItem(table_item)
                    col_name = col[0]
                    col_type = col[1]
                    col_item.setText(0, f"{col_name} ({col_type})")
                    col_item.setIcon(0, self.icon_column)
                    col_item.setData(0, Qt.UserRole, {'type': 'column', 'name': col_name})
            elif db_type == 'SQLite':
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                for col in columns:
                    col_item = QTreeWidgetItem(table_item)
                    col_name = col[1]
                    col_type = col[2]
                    col_item.setText(0, f"{col_name} ({col_type})")
                    col_item.setIcon(0, self.icon_column)
                    col_item.setData(0, Qt.UserRole, {'type': 'column', 'name': col_name})
            elif db_type == 'DuckDB':
                # DuckDB 需要特殊处理文件路径
                if '/' in table_name or '\\' in table_name:
                    # 文件路径，使用引号包裹
                    cursor.execute(f"DESCRIBE '{table_name}'")
                else:
                    cursor.execute(f"DESCRIBE {table_name}")
                columns = cursor.fetchall()
                for col in columns:
                    col_item = QTreeWidgetItem(table_item)
                    col_name = col[0]
                    col_type = col[1]
                    col_item.setText(0, f"{col_name} ({col_type})")
                    col_item.setIcon(0, self.icon_column)
                    col_item.setData(0, Qt.UserRole, {'type': 'column', 'name': col_name})
            
            cursor.close()
            
        except Exception as e:
            error_item = QTreeWidgetItem(table_item)
            error_item.setText(0, self.tr('tree_load_columns_failed', str(e)))
    
    def load_databases_list(self, parent_item, cursor, connection_name, db_type='MySQL'):
        """加载数据库列表（用于未指定数据库的连接）"""
        try:
            databases = []

            # 根据数据库类型执行不同的查询
            if db_type in ['MySQL', 'StarRocks']:
                cursor.execute("SHOW DATABASES")
                databases = cursor.fetchall()
                # MySQL/StarRocks 的系统数据库列表
                system_dbs = ['information_schema', 'mysql', 'performance_schema', 'sys']
            elif db_type == 'PostgreSQL':
                cursor.execute("SELECT datname FROM pg_database WHERE datistemplate = false")
                databases = cursor.fetchall()
                # PostgreSQL 的系统数据库列表
                system_dbs = ['postgres', 'template0', 'template1']

            # 创建数据库节点
            databases_node = QTreeWidgetItem(parent_item)
            databases_node.setText(0, self.tr('databases_list'))
            databases_node.setIcon(0, self.icon_database)
            databases_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'databases'})

            for db in databases:
                db_name = db[0]
                db_item = QTreeWidgetItem(databases_node)

                # 系统数据库用灰色显示
                if db_name in system_dbs:
                    db_item.setText(0, db_name)
                    db_item.setIcon(0, self.icon_database_sys)
                else:
                    db_item.setText(0, db_name)
                    db_item.setIcon(0, self.icon_database)

                db_item.setData(0, Qt.UserRole, {
                    'type': 'database',
                    'name': db_name,
                    'connection': connection_name,
                    'db_type': db_type  # 添加数据库类型信息
                })

                # 添加占位符，使数据库节点可展开（但不显示）
                placeholder = QTreeWidgetItem(db_item)
                placeholder.setHidden(True)  # 隐藏占位符，避免显示空白行
                placeholder.setData(0, Qt.UserRole, {'type': 'placeholder'})

            databases_node.setExpanded(True)
            self.status_bar.showMessage(self.tr('msg_loaded_n_databases', len(databases)))

            # 确保父节点保持展开状态
            parent_item.setExpanded(True)

        except Exception as e:
            error_item = QTreeWidgetItem(parent_item)
            error_item.setText(0, self.tr('tree_load_db_list_failed', str(e)))
    
    def load_database_objects_for_db(self, db_item, db_data):
        """加载特定数据库的对象（表、视图等）"""
        # 检查是否已加载
        if db_item.childCount() > 0:
            first_child = db_item.child(0)
            first_child_data = first_child.data(0, Qt.UserRole)
            if first_child_data and first_child_data.get('type') != 'placeholder':
                # 已加载，保持展开状态
                db_item.setExpanded(True)
                for i in range(db_item.childCount()):
                    db_item.child(i).setExpanded(True)
                return
        
        # 清除占位符
        db_item.takeChildren()
        
        db_name = db_data.get('name')
        connection_name = db_data.get('connection')
        
        if connection_name not in self.active_connectors:
            error_item = QTreeWidgetItem(db_item)
            error_item.setText(0, self.tr('tree_connection_not_active'))
            return
        
        try:
            connector = self.active_connectors[connection_name]

            # 使用公共方法获取表和视图（支持所有数据库类型）
            tables, views = self._fetch_tables_and_views(connector, db_name)

            # 使用公共方法填充树（数据库节点下使用分类模式）
            self._populate_db_objects_tree(
                db_item, tables, views, connection_name,
                db_name=db_name, show_categories=True
            )
            
            db_item.setExpanded(True)
            self.status_bar.showMessage(self.tr('msg_loaded_database_summary', db_name, len(tables), len(views)))
            
        except Exception as e:
            error_item = QTreeWidgetItem(db_item)
            error_item.setText(0, self.tr('tree_load_failed_short', str(e)))
            self.status_bar.showMessage(self.tr('msg_load_db_objects_failed', str(e)))
    
    def show_context_menu(self, pos):
        """显示右键菜单"""
        item = self.conn_tree.itemAt(pos)
        if not item:
            return
        
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        # 自动激活对应的连接
        self._activate_connection_for_item(item)
        
        item_type = data.get('type')
        
        # 数据库节点的右键菜单
        if item_type == 'database':
            self.show_database_context_menu(pos, item, data)
            return
        
        # 表/视图的右键菜单
        if item_type in ['table', 'view']:
            self.show_table_context_menu(pos, item, data)
            return
        
        # 连接的右键菜单
        if item_type != 'connection':
            return

        menu = QMenu()
        
        # 检查是否已连接
        name = data.get('name')
        is_connected = name in self.active_connectors
        
        if is_connected:
            # 已连接，显示刷新和断开选项
            refresh_action = QAction(self.tr('context_refresh'), self)
            refresh_action.triggered.connect(lambda: self.refresh_database_objects(item, name))
            menu.addAction(refresh_action)
            
            disconnect_action = QAction(self.tr('context_disconnect'), self)
            disconnect_action.triggered.connect(lambda: self.disconnect_database(name))
            menu.addAction(disconnect_action)
            
            menu.addSeparator()
        else:
            # 未连接，显示连接选项
            connect_action = QAction(self.tr('context_connect'), self)
            connect_action.triggered.connect(lambda: self.connect_to_database(item))
            menu.addAction(connect_action)
            
            menu.addSeparator()

        edit_action = QAction(self.tr('context_edit'), self)
        edit_action.triggered.connect(self.edit_connection)
        menu.addAction(edit_action)

        delete_action = QAction(self.tr('context_delete'), self)
        delete_action.triggered.connect(self.delete_connection)
        menu.addAction(delete_action)

        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def show_database_context_menu(self, pos, item, data):
        """显示数据库节点的右键菜单"""
        db_name = data.get('name')
        connection_name = data.get('connection')

        menu = QMenu()

        # 使用此数据库
        use_action = QAction(f"{self.tr('context_use_database')} '{db_name}'", self)
        use_action.triggered.connect(lambda: self.use_database(connection_name, db_name))
        menu.addAction(use_action)

        menu.addSeparator()

        # 刷新数据库对象
        refresh_action = QAction(self.tr('context_refresh'), self)
        refresh_action.triggered.connect(lambda: self.refresh_database_node(item, connection_name, db_name))
        menu.addAction(refresh_action)

        menu.addSeparator()

        # 查看数据库信息
        info_action = QAction(self.tr('context_database_info'), self)
        info_action.triggered.connect(lambda: self.show_database_info(db_name))
        menu.addAction(info_action)

        menu.addSeparator()

        # 导出数据库结构
        export_schema_action = QAction(self.tr('context_export_schema'), self)
        export_schema_action.triggered.connect(lambda: self.export_database_schema(connection_name, db_name))
        menu.addAction(export_schema_action)

        # 导出数据库结构和数据
        export_all_action = QAction(self.tr('context_export_schema_data'), self)
        export_all_action.triggered.connect(lambda: self.export_database_schema_and_data(connection_name, db_name))
        menu.addAction(export_all_action)

        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def use_database(self, connection_name, db_name):
        """切换到指定的数据库"""
        if connection_name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', connection_name))
            return
        
        try:
            connector = self.active_connectors[connection_name]
            if hasattr(connector, 'get_database_type'):
                db_type = connector.get_database_type()
            else:
                db_type = "MySQL"

            if db_type not in ['MySQL', 'StarRocks']:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_db_type_switch_not_supported'))
                return

            connection = connector.get_connection()
            if not connection:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_get_connection_handle_failed', connection_name))
                return

            try:
                if hasattr(connection, 'select_db'):
                    connection.select_db(db_name)
                else:
                    cursor = connection.cursor()
                    cursor.execute(f"USE {self.escape_identifier(db_name)}")
                    cursor.close()
            except Exception:
                cursor = connection.cursor()
                cursor.execute(f"USE {self.escape_identifier(db_name)}")
                cursor.close()

            if hasattr(connector, 'config') and isinstance(connector.config, dict):
                connector.config['database'] = db_name
            
            # 更新配置中的数据库名
            if connection_name in self.connections:
                self.connections[connection_name]['database'] = db_name
                # 保存到配置
                self.config_manager.save_connection(self.connections[connection_name])
            
            # 重新加载数据库对象
            root = self.conn_tree.invisibleRootItem()
            for i in range(root.childCount()):
                child = root.child(i)
                child_data = child.data(0, Qt.UserRole)
                if child_data and child_data.get('name') == connection_name:
                    self.load_database_objects(child, connection_name)
                    break

            self.current_connector = connector

            config = self.connections.get(connection_name, {})
            if db_type in ['MySQL', 'StarRocks', 'PostgreSQL']:
                status_text = self.tr('status_connected_to_db', db_name, config.get('host', ''), config.get('port', ''))
            else:
                status_text = self.tr('status_connected_to', connection_name)
            if hasattr(self, 'connection_status') and self.connection_status:
                self.connection_status.setText(status_text)
            current_query_tab = self.get_current_query_tab()
            if current_query_tab:
                current_query_tab.connection_name = connection_name
                current_query_tab.update_connection_status(status_text)
            
            self.status_bar.showMessage(self.tr('msg_switched_to_database', db_name))
            
        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_switch_database_failed_generic', str(e)))
    
    def show_database_info(self, db_name):
        """显示数据库信息"""
        sql = f"""
SELECT
    TABLE_SCHEMA as '数据库',
    COUNT(*) as '表数量',
    SUM(TABLE_ROWS) as '总行数',
    SUM(DATA_LENGTH + INDEX_LENGTH) as '总大小(字节)'
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = '{db_name}'
GROUP BY TABLE_SCHEMA;
"""
        self.sql_editor.setPlainText(sql)
        self.execute_queries()

    def export_database_schema(self, connection_name: str, db_name: str):
        """导出数据库结构（DDL）"""
        if connection_name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', connection_name))
            return

        # 选择保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{db_name}_schema_{timestamp}.sql"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr('file_dialog_export_schema'),
            default_filename,
            self.tr('file_filter_sql_all')
        )

        if not file_path:
            return

        try:
            connector = self.active_connectors[connection_name]
            exporter = DatabaseExporter(connector)

            # 显示进度提示
            self.status_bar.showMessage(self.tr('msg_exporting_schema', db_name))
            QApplication.processEvents()

            # 导出结构
            sql_content = exporter.export_schema(db_name, include_drop=True)

            # 保存到文件
            if exporter.save_to_file(sql_content, file_path):
                QMessageBox.information(
                    self,
                    self.tr('dialog_success'),
                    self.tr('msg_export_schema_saved_to', file_path)
                )
                self.status_bar.showMessage(self.tr('msg_export_schema_success', file_path))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_save_file_failed'))

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_export_schema_failed', str(e)))
            self.status_bar.showMessage(self.tr('msg_export_failed_status', str(e)))

    def export_database_schema_and_data(self, connection_name: str, db_name: str):
        """导出数据库结构和数据（DDL + DML）"""
        if connection_name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', connection_name))
            return

        # 确认操作
        reply = QMessageBox.question(
            self,
            self.tr('dialog_confirm'),
            self.tr('msg_confirm_export_schema_data', db_name),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # 选择保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{db_name}_full_{timestamp}.sql"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr('file_dialog_export_schema_data'),
            default_filename,
            self.tr('file_filter_sql_all')
        )

        if not file_path:
            return

        try:
            connector = self.active_connectors[connection_name]
            exporter = DatabaseExporter(connector)

            # 显示进度提示
            self.status_bar.showMessage(self.tr('msg_exporting_schema_data', db_name))
            QApplication.processEvents()

            # 导出结构和数据
            sql_content = exporter.export_schema_and_data(db_name, batch_size=500)

            # 保存到文件
            if exporter.save_to_file(sql_content, file_path):
                QMessageBox.information(
                    self,
                    self.tr('dialog_success'),
                    self.tr('msg_export_schema_data_saved_to', file_path)
                )
                self.status_bar.showMessage(self.tr('msg_export_schema_data_success', file_path))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_save_file_failed'))

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_export_schema_data_failed', str(e)))
            self.status_bar.showMessage(self.tr('msg_export_failed_status', str(e)))

    def show_table_context_menu(self, pos, item, data):
        """显示表/视图的右键菜单"""
        table_name = data.get('name')
        item_type = data.get('type')
        
        menu = QMenu()
        
        # 预览前200行
        preview_action = QAction(self.tr('context_preview_200'), self)
        preview_action.triggered.connect(lambda: self.preview_table_data(table_name, 200))
        menu.addAction(preview_action)
        
        menu.addSeparator()
        
        # 查询数据
        query_action = QAction(self.tr('context_query_data'), self)
        query_action.triggered.connect(lambda: self.query_table_data(table_name))
        menu.addAction(query_action)
        
        # 查询全部
        query_all_action = QAction(self.tr('context_query_all'), self)
        query_all_action.triggered.connect(lambda: self.query_table_all(table_name))
        menu.addAction(query_all_action)
        
        menu.addSeparator()
        
        # 查看表结构
        desc_action = QAction(self.tr('context_view_structure'), self)
        desc_action.triggered.connect(lambda: self.describe_table(table_name))
        menu.addAction(desc_action)
        
        menu.addSeparator()
        
        # 导出数据
        export_action = QAction(self.tr('context_export_data'), self)
        export_action.triggered.connect(lambda: self.export_table_data(table_name))
        menu.addAction(export_action)
        
        menu.addSeparator()
        
        # 复制表名
        copy_action = QAction(self.tr('context_copy_name'), self)
        copy_action.triggered.connect(lambda: self.copy_table_name(table_name))
        menu.addAction(copy_action)
        
        # 生成 SQL
        gen_select_action = QAction(self.tr('context_generate_select'), self)
        gen_select_action.triggered.connect(lambda: self.generate_select_sql(table_name))
        menu.addAction(gen_select_action)
        
        if item_type == 'table':
            menu.addSeparator()
            
            # 清空表
            truncate_action = QAction(self.tr('context_truncate_table'), self)
            truncate_action.triggered.connect(lambda: self.truncate_table(table_name))
            menu.addAction(truncate_action)
            
            # 删除表
            drop_action = QAction(self.tr('context_drop_table'), self)
            drop_action.triggered.connect(lambda: self.drop_table(table_name))
            menu.addAction(drop_action)
        
        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def refresh_database_objects(self, item, name):
        """刷新数据库对象列表"""
        if name not in self.active_connectors:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', name))
            return

        # 重新加载数据库对象
        self.load_database_objects(item, name)
        self.status_bar.showMessage(self.tr('msg_connection_refreshed', name))

    def refresh_database_node(self, item, connection_name, db_name):
        """刷新特定数据库节点下的对象（表、视图等）"""
        try:
            if connection_name not in self.active_connectors:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', connection_name))
                return

            connector = self.active_connectors[connection_name]

            # 清空现有的子节点（保留数据库节点本身）
            was_expanded = item.isExpanded()
            item.takeChildren()

            # 使用公共方法获取表和视图
            tables, views = self._fetch_tables_and_views(connector, db_name)

            # 使用公共方法填充树
            self._populate_db_objects_tree(
                item, tables, views, connection_name,
                db_name=db_name, show_categories=True
            )

            # 恢复展开状态
            item.setExpanded(was_expanded)

            self.status_bar.showMessage(self.tr('msg_database_refreshed', db_name))

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_refresh_failed', str(e)))

    def auto_refresh_after_ddl(self, connection_name):
        """DDL 操作后自动刷新表列表"""
        if connection_name not in self.active_connectors:
            return
        
        # 在树中找到对应的连接节点
        root = self.conn_tree.invisibleRootItem()
        for i in range(root.childCount()):
            child = root.child(i)
            child_data = child.data(0, Qt.UserRole)
            if child_data and child_data.get('name') == connection_name:
                # 刷新该连接的数据库对象
                self.load_database_objects(child, connection_name)
                self.status_bar.showMessage(self.tr('msg_auto_refreshed_tables', connection_name))
                break
    
    def disconnect_database(self, name):
        """断开数据库连接"""
        if name not in self.active_connectors:
            return
        
        reply = QMessageBox.question(
            self, self.tr('dialog_confirm'),
            self.tr('msg_confirm_disconnect', name),
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # 断开连接
            connector = self.active_connectors[name]
            connector.disconnect()
            del self.active_connectors[name]
            
            # 更新UI
            root = self.conn_tree.invisibleRootItem()
            for i in range(root.childCount()):
                child = root.child(i)
                child_data = child.data(0, Qt.UserRole)
                if child_data and child_data.get('name') == name:
                    # 移除 ✓ 标记
                    child.setText(0, name)
                    # 清除子节点
                    child.takeChildren()
                    # 添加占位符
                    placeholder = QTreeWidgetItem(child)
                    placeholder.setText(0, self.tr('loading'))
                    placeholder.setData(0, Qt.UserRole, {'type': 'placeholder'})
                    break
            
            # 如果是当前连接，清除
            if self.current_connector == connector:
                self.current_connector = None
            
        self.status_bar.showMessage(self.tr('msg_disconnected', name))
    
    # ==================== 表操作方法 ====================
    
    def preview_table_data(self, table_name, limit=200):
        """快速预览表数据 - 直接执行并显示结果，不修改编辑器内容"""
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return

        try:
            import time
            start_time = time.time()
            conn = self.current_connector.get_connection()
            cursor = conn.cursor()
            escaped_table = self.escape_identifier(table_name)
            
            db_type = "MySQL"
            if hasattr(self.current_connector, 'get_database_type'):
                db_type = self.current_connector.get_database_type()
            
            if db_type in ['MySQL', 'StarRocks', 'PostgreSQL', 'DuckDB', 'SQLite']:
                sql = f"SELECT * FROM {escaped_table} LIMIT {limit}"
            else:
                sql = f"SELECT * FROM {escaped_table} LIMIT {limit}"
            
            cursor.execute(sql)
            
            if cursor.description:
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                execution_time_ms = int((time.time() - start_time) * 1000)
                
                tab_title = f"{table_name} ({len(rows)} rows, {execution_time_ms}ms)"
                result_tab = ResultTab(sql, columns, rows, table_name, self)
                self.result_tabs.addTab(result_tab, tab_title)
                self.result_tabs.setCurrentWidget(result_tab)
                
                self.status_bar.showMessage(
                    self.tr('msg_preview_complete', table_name, len(rows), execution_time_ms))
            else:
                self.status_bar.showMessage(self.tr('msg_no_data'))
                
        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), str(e))

    def query_table_data(self, table_name):
        """查询表数据（前100行）"""
        escaped_table = self.escape_identifier(table_name)
        sql = f"SELECT * FROM {escaped_table} LIMIT 100"
        self.sql_editor.setPlainText(sql)
        self.execute_queries()

    def query_table_all(self, table_name):
        """查询表全部数据"""
        reply = QMessageBox.question(
            self, self.tr('confirm_query_all'),
            self.tr('confirm_query_all_msg', table_name),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            escaped_table = self.escape_identifier(table_name)
            sql = f"SELECT * FROM {escaped_table}"
            self.sql_editor.setPlainText(sql)
            self.execute_queries()
    
    def describe_table(self, table_name):
        """查看表结构"""
        if not self.current_connector:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return

        # 根据数据库类型使用不同的查询
        db_type = "MySQL"
        if hasattr(self.current_connector, 'get_database_type'):
            db_type = self.current_connector.get_database_type()

        escaped_table = self.escape_identifier(table_name)
        if db_type in ['MySQL', 'StarRocks', 'PostgreSQL']:
            if db_type == 'PostgreSQL':
                sql = f"SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns WHERE table_name = '{table_name}' ORDER BY ordinal_position"
            else:
                sql = f"DESC {escaped_table}"
        elif db_type == 'SQLite':
            sql = f"PRAGMA table_info({table_name})"
        elif db_type == 'DuckDB':
            sql = f"DESCRIBE {escaped_table}"
        else:
            sql = f"DESC {escaped_table}"

        self.sql_editor.setPlainText(sql)
        self.execute_queries()

    def export_table_data(self, table_name):
        """导出表数据"""
        # 先查询数据
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return

        try:
            conn = self.current_connector.get_connection()
            cursor = conn.cursor()
            escaped_table = self.escape_identifier(table_name)
            cursor.execute(f"SELECT * FROM {escaped_table}")
            
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            cursor.close()
            
            if not rows:
                self.status_bar.showMessage(self.tr('msg_table_no_data'))
                return
            
            # 选择导出格式
            file_path, _ = QFileDialog.getSaveFileName(
                self, self.tr('file_dialog_export_data'),
                f"{table_name}.sql",
                self.tr('file_filter_sql_csv')
            )
            
            if file_path:
                if file_path.endswith('.csv'):
                    # 导出为 CSV
                    import csv
                    with open(file_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f)
                        writer.writerow(columns)
                        writer.writerows(rows)
                else:
                    # 导出为 SQL
                    generator = InsertSQLGenerator(table_name, columns)
                    sql_content = generator.generate_insert_sql(rows)
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(sql_content)
                
                self.status_bar.showMessage(self.tr('msg_data_exported_to', file_path))
        
        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_export_failed', str(e)))
    
    def copy_table_name(self, table_name):
        """复制表名到剪贴板"""
        from PyQt5.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        clipboard.setText(table_name)
        self.status_bar.showMessage(self.tr('msg_table_name_copied', table_name))

    def generate_select_sql(self, table_name):
        """生成 SELECT 语句"""
        escaped_table = self.escape_identifier(table_name)
        sql = f"SELECT * FROM {escaped_table} LIMIT 100;"
        self.sql_editor.setPlainText(sql)
        self.status_bar.showMessage(self.tr('msg_select_generated'))

    def truncate_table(self, table_name):
        """清空表数据"""
        reply = QMessageBox.question(
            self, self.tr('confirm_truncate'),
            self.tr('confirm_truncate_msg', table_name),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 执行 TRUNCATE 并验证结果
            escaped_table = self.escape_identifier(table_name)
            sql = f"TRUNCATE TABLE {escaped_table};\nSELECT * FROM {escaped_table} LIMIT 10;"
            self.sql_editor.setPlainText(sql)
            self.execute_queries()

    def drop_table(self, table_name):
        """删除表"""
        reply = QMessageBox.question(
            self, self.tr('confirm_drop'),
            self.tr('confirm_drop_msg', table_name),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            escaped_table = self.escape_identifier(table_name)
            sql = f"DROP TABLE {escaped_table}"
            self.sql_editor.setPlainText(sql)
            self.execute_queries()

    def save_connections(self):
        """保存连接配置到 SQLite 数据库"""
        # 不需要手动保存，ConfigManager 已经在每次操作时自动保存
        pass

    def load_snippets(self):
        """加载常用片段到所有查询标签页"""
        snippets = self.config_manager.get_all_snippets()
        
        # 检查 query_tabs 是否已创建
        if not hasattr(self, 'query_tabs'):
            return
        
        # 更新所有查询标签页的片段列表
        for i in range(self.query_tabs.count()):
            query_tab = self.query_tabs.widget(i)
            if isinstance(query_tab, QueryTab):
                query_tab.load_snippets(snippets)
    
    def load_connections(self):
        """从 SQLite 数据库加载连接配置"""
        try:
            self.connections = self.config_manager.get_all_connections()
            self.refresh_connections()
        except Exception as e:
            self.status_bar.showMessage(self.tr('msg_load_connections_failed', str(e)))
    
    # ==================== AI 功能 ====================
    
    def init_ai_generator(self):
        """从 SQLite 数据库初始化 AI 生成器"""
        try:
            config = self.config_manager.get_ai_config()
            if config and config.get('api_url') and config.get('api_key'):
                self.ai_generator = AISQLGenerator(
                    config['api_url'],
                    config['api_key'],
                    config.get('model', 'gpt-3.5-turbo')
                )
        except Exception as e:
            pass
    
    def show_about(self):
        """显示关于对话框"""
        QMessageBox.about(self, self.tr('about_title'), self.tr('about_text'))
    
    def open_ai_config(self):
        """打开 AI 配置对话框"""
        dialog = AIConfigDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            # 重新初始化 AI 生成器
            self.init_ai_generator()
            if self.ai_generator:
                self.status_bar.showMessage(self.tr('msg_ai_config_saved'))
    
    def open_cross_db_transfer(self):
        """打开跨库传输对话框"""
        if len(self.connections) < 2:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_need_two_connections_cross_db'))
            return
        
        if len(self.active_connectors) < 2:
            QMessageBox.information(
                self, self.tr('dialog_info'),
                self.tr('msg_cross_db_need_two_active')
            )
            return
        
        dialog = CrossDBTransferDialog(self, self.connections, self.active_connectors, self.language_manager)
        dialog.exec_()
    
    def generate_sql_from_ai(self):
        """使用 AI 生成 SQL"""
        prompt = self.ai_input.toPlainText().strip()
        if not prompt:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_enter_query_description'))
            return
        
        if not self.ai_generator:
            reply = QMessageBox.question(
                self, self.tr('dialog_ai_not_configured_title'),
                self.tr('msg_ai_not_configured_prompt'),
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.open_ai_config()
            return
        
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return
        
        try:
            # 添加用户输入到历史
            self.add_to_ai_history(f"👤 你: {prompt}", "user")
            
            # 获取数据库架构信息
            schema_info = self.get_schema_info()
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.current_connector, 'get_database_type'):
                db_type = self.current_connector.get_database_type()
            
            self.status_bar.showMessage(self.tr('msg_generating_sql'))
            self.ai_generate_btn.setEnabled(False)
            
            # 生成 SQL
            success, result = self.ai_generator.generate_sql(prompt, schema_info, db_type)
            
            if success:
                # 添加 AI 回复到历史
                self.add_to_ai_history(f"🤖 AI: 已生成 SQL", "assistant")
                
                # 将生成的 SQL 插入到当前查询标签页
                current_tab = self.get_current_query_tab()
                if current_tab:
                    current_tab.set_sql_text(result)
                else:
                    # 如果没有查询标签页，创建一个新的
                    new_tab = self.new_query_tab()
                    new_tab.set_sql_text(result)
                
                self.status_bar.showMessage(self.tr('msg_sql_generated_success'))
                self.ai_input.clear()
            else:
                self.add_to_ai_history(f"❌ 错误: {result}", "error")
                QMessageBox.critical(self, self.tr('dialog_error'), result)
                self.status_bar.showMessage(self.tr('msg_generate_sql_failed_short'))
        
        except Exception as e:
            self.add_to_ai_history(f"❌ 错误: {str(e)}", "error")
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_generate_sql_failed', str(e)))
            self.status_bar.showMessage(self.tr('msg_generate_sql_failed_short'))
        finally:
            self.ai_generate_btn.setEnabled(True)
    
    def add_to_ai_history(self, message: str, msg_type: str = "user"):
        """添加消息到 AI 对话历史"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # 根据消息类型设置颜色
        if msg_type == "user":
            color = "#1f2937"
        elif msg_type == "assistant":
            color = "#4b5563"
        else:  # error
            color = "#991b1b"
        
        html = f'<p style="color: {color}; margin: 5px 0;"><small style="color: #9ca3af;">[{timestamp}]</small> {message}</p>'
        self.ai_history.append(html)
        
        # 滚动到底部
        scrollbar = self.ai_history.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def clear_ai_history(self):
        """清空 AI 对话历史"""
        self.ai_history.clear()
    
    def load_file_to_duckdb(self):
        """加载文件到数据库 - 使用文件导入对话框"""
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return
        
        # 使用文件导入对话框（支持 CSV、JSON、Excel）
        dialog = FileImportDialog(self, self.current_connector, self.language_manager)
        if dialog.exec_() == QDialog.Accepted:
            # 刷新当前连接的数据库对象树
            # 找到当前活动的连接节点
            current_conn_name = None
            for name, connector in self.active_connectors.items():
                if connector == self.current_connector:
                    current_conn_name = name
                    break
            
            if current_conn_name:
                root = self.conn_tree.invisibleRootItem()
                for i in range(root.childCount()):
                    child = root.child(i)
                    child_data = child.data(0, Qt.UserRole)
                    if child_data and child_data.get('name') == current_conn_name:
                        # 找到对应的连接节点，刷新它
                        self.load_database_objects(child, current_conn_name)
                        self.status_bar.showMessage(self.tr('msg_file_import_success_refreshed'))
                        break
    
    def copy_to_clipboard(self, text: str):
        """复制文本到剪贴板"""
        from PyQt5.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        self.status_bar.showMessage(self.tr('msg_copied_to_clipboard'))
    
    def get_schema_info(self) -> dict:
        """获取数据库架构信息"""
        schema_info = {}
        
        if not self.current_connector or not self.current_connector.is_connected():
            return schema_info
        
        try:
            connection = self.current_connector.get_connection()
            cursor = connection.cursor()
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.current_connector, 'get_database_type'):
                db_type = self.current_connector.get_database_type()
            
            # 获取所有表
            tables = []
            if db_type in ['MySQL', 'StarRocks']:
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            elif db_type == 'PostgreSQL':
                cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")
                tables = [row[0] for row in cursor.fetchall()]
            elif db_type == 'SQLite':
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
                tables = [row[0] for row in cursor.fetchall()]
            elif db_type == 'DuckDB':
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            
            # 对每个表获取列信息
            for table_name in tables:
                try:
                    if db_type in ['MySQL', 'StarRocks']:
                        cursor.execute(f"DESCRIBE `{table_name}`")
                        schema_info[table_name] = [col[0] for col in cursor.fetchall()]
                    elif db_type == 'PostgreSQL':
                        cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_name = %s ORDER BY ordinal_position", (table_name,))
                        schema_info[table_name] = [col[0] for col in cursor.fetchall()]
                    elif db_type == 'SQLite':
                        cursor.execute(f"PRAGMA table_info({table_name})")
                        schema_info[table_name] = [col[1] for col in cursor.fetchall()]
                    elif db_type == 'DuckDB':
                        cursor.execute(f"DESCRIBE {table_name}")
                        schema_info[table_name] = [col[0] for col in cursor.fetchall()]
                except Exception:
                    pass
            
            cursor.close()
        except Exception as e:
            pass
        
        return schema_info

    # ==================== 查询执行 ====================

    def execute_queries(self):
        """执行查询（支持多条，支持跨库查询）"""
        import time
        
        # 获取选中的文本，如果没有选中则获取全部文本
        cursor = self.sql_editor.textCursor()
        if cursor.hasSelection():
            sql_text = cursor.selectedText().strip()
            # PyQt 中 selectedText() 使用 \u2029 作为段落分隔符，需要替换为 \n
            sql_text = sql_text.replace('\u2029', '\n')
        else:
            sql_text = self.sql_editor.toPlainText().strip()
        
        if not sql_text:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_sql_selected'))
            return

        current_query_tab = self.get_current_query_tab()
        if current_query_tab:
            if not self.activate_query_tab_connection(current_query_tab, show_message=True):
                return
            if not self._apply_selected_database_for_query_tab(current_query_tab, show_message=True):
                return

        # 检查是否是跨库查询
        cross_db_executor = CrossDBSQLExecutor(self.active_connectors, self.current_connector)
        is_cross_db = cross_db_executor.is_cross_db_query(sql_text)
        
        if is_cross_db:
            # 显示跨库查询信息
            info = cross_db_executor.get_cross_db_info(sql_text)
            self.status_bar.showMessage(info.replace('\n', ' | '))

            # 设置查询标签页状态：正在执行
            current_query_tab = self.get_current_query_tab()
            if current_query_tab:
                current_query_tab.execute_btn.setEnabled(False)

            self.progress_bar.setVisible(True)

            start_time = time.time()
            try:
                success, result, error = cross_db_executor.execute_cross_db_query(sql_text)
                execution_time_ms = int((time.time() - start_time) * 1000)
            finally:
                self.progress_bar.setVisible(False)
                if current_query_tab:
                    current_query_tab.execute_btn.setEnabled(True)
            
            # 记录查询日志
            connection_name = self.tr('cross_db_query_connection')
            row_count = 0
            
            if success:
                if isinstance(result, tuple) and len(result) == 2:
                    # SELECT 查询结果
                    columns, rows = result
                    row_count = len(rows)
                    self.display_cross_db_result(sql_text, columns, rows)
                    self.status_bar.showMessage(self.tr('msg_cross_db_query_success', row_count))
                    
                    # 记录成功日志
                    self.config_manager.add_query_history(
                        connection_name, sql_text, execution_time_ms, row_count, 'success', None
                    )
                else:
                    # INSERT 等操作结果
                    row_count = result if isinstance(result, int) else 0
                    # 成功信息已在状态栏显示，不需要弹框
                    self.status_bar.showMessage(self.tr('msg_cross_db_op_success', error))
                    
                    # 记录成功日志
                    self.config_manager.add_query_history(
                        connection_name, sql_text, execution_time_ms, row_count, 'success', None
                    )
                    
                    # 检查是否是 DDL 操作，如果是则刷新相关连接的表列表
                    sql_upper = sql_text.upper()
                    ddl_keywords = ['CREATE TABLE', 'DROP TABLE', 'ALTER TABLE', 'TRUNCATE TABLE', 'RENAME TABLE']
                    if any(keyword in sql_upper for keyword in ddl_keywords):
                        # 解析 SQL 中涉及的连接名
                        cross_db_executor = CrossDBSQLExecutor(self.active_connectors, self.current_connector)
                        references = cross_db_executor.parse_cross_db_references(sql_text)
                        affected_connections = set([conn_name for conn_name, _, _ in references])
                        
                        # 刷新所有涉及的连接
                        for conn_name in affected_connections:
                            self.auto_refresh_after_ddl(conn_name)
            else:
                # 不使用弹窗，改为在结果区域显示错误
                self.status_bar.showMessage(self.tr('msg_cross_db_query_failed'))
                
                # 在结果区域显示错误信息
                self.result_tabs.clear()
                error_tab = QWidget()
                error_layout = QVBoxLayout(error_tab)
                
                # 标题和复制按钮
                header_layout = QHBoxLayout()
                error_label = QLabel(self.tr('cross_db_query_failed_label'))
                error_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #d32f2f; padding: 10px;")
                header_layout.addWidget(error_label)
                header_layout.addStretch()
                
                # 复制按钮
                copy_btn = QPushButton(self.tr('cross_db_copy_error'))
                copy_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #f44336;
                        color: white;
                        border: none;
                        padding: 8px 16px;
                        border-radius: 4px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #d32f2f;
                    }
                """)
                error_msg = self.tr('cross_db_error_info', error, sql_text)
                copy_btn.clicked.connect(lambda: self.copy_to_clipboard(error_msg))
                header_layout.addWidget(copy_btn)
                
                error_layout.addLayout(header_layout)
                
                error_text = QTextEdit()
                error_text.setPlainText(error_msg)
                error_text.setReadOnly(True)
                error_text.setStyleSheet(
                    "QTextEdit { background-color: #ffebee; color: #c62828; padding: 10px; "
                    "font-family: Consolas, monospace; font-size: 11pt; }"
                )
                from PyQt5.QtGui import QFont
                font = QFont("Consolas", 11)
                error_text.setFont(font)
                error_layout.addWidget(error_text)
                
                self.result_tabs.addTab(error_tab, self.tr('error_tab'))
                
                # 记录失败日志
                self.config_manager.add_query_history(
                    connection_name, sql_text, execution_time_ms, 0, 'error', error
                )
            
            return
        
        # 普通查询（非跨库）
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return

        # 解析多条 SQL（按分号分隔）
        sql_list = self.parse_sql_statements(sql_text)

        if not sql_list:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_valid_sql'))
            return

        # 开始执行
        self.progress_bar.setVisible(True)
        self.status_bar.showMessage(self.tr('msg_executing_n_queries', len(sql_list)))

        # 获取当前查询标签页（在创建 worker 前）
        current_query_tab = self.get_current_query_tab()

        # 创建工作线程
        self.worker = QueryWorker(self.current_connector, sql_list, tr=self.tr)
        self.worker.progress.connect(self.status_bar.showMessage)
        self.worker.result_ready.connect(self.on_query_result)
        self.worker.finished.connect(self.on_query_finished)

        # 设置查询标签页的 worker
        if current_query_tab:
            current_query_tab.set_worker(self.worker)

        self.worker.start()

    def parse_sql_statements(self, sql_text):
        """解析多条 SQL 语句"""
        statements = []
        current_sql = []
        in_quote = False
        quote_char = None

        for char in sql_text:
            if char in ("'", '"') and (not in_quote or quote_char == char):
                in_quote = not in_quote
                quote_char = char if in_quote else None
                current_sql.append(char)
            elif char == ';' and not in_quote:
                current_sql.append(char)
                sql = ''.join(current_sql).strip()
                if sql:
                    # 去掉注释和多余空格
                    lines = []
                    for line in sql.split('\n'):
                        line = line.split('--')[0].strip()
                        if line:
                            lines.append(line)
                    clean_sql = '\n'.join(lines)

                    # 只有在清理后有内容时才添加
                    if clean_sql:
                        # 提取表名
                        table_name = self.extract_table_name(clean_sql)
                        statements.append((clean_sql, table_name))
                current_sql = []
            else:
                current_sql.append(char)

        # 处理最后一条（没有分号的情况）
        if current_sql:
            sql = ''.join(current_sql).strip()
            if sql:
                # 去掉注释
                lines = []
                for line in sql.split('\n'):
                    line = line.split('--')[0].strip()
                    if line:
                        lines.append(line)
                clean_sql = '\n'.join(lines)
                
                # 只有在清理后有内容时才添加
                if clean_sql:
                    table_name = self.extract_table_name(clean_sql)
                    statements.append((clean_sql, table_name))

        return statements

    @staticmethod
    def extract_table_name(sql):
        """从 SQL 中提取表名"""
        import re
        sql_upper = sql.upper()
        # 匹配 FROM 或 INTO 后的表名
        match = re.search(r'\bFROM\s+[`"\'"]?([a-zA-Z_][a-zA-Z0-9_]*)', sql_upper)
        if match:
            return match.group(1).lower()
        match = re.search(r'\bINTO\s+[`"\'"]?([a-zA-Z_][a-zA-Z0-9_]*)', sql_upper)
        if match:
            return match.group(1).lower()
        return "table"

    def display_cross_db_result(self, sql: str, columns: list, rows: list):
        """显示跨库查询结果"""
        # 清空之前的标签页
        self.result_tabs.clear()
        
        # 添加结果标签页
        tab = ResultTab(sql, columns, rows, self.tr('cross_db_query_connection'), main_window=self)
        self.result_tabs.addTab(tab, self.tr('cross_db_result'))
        
        self.export_all_action.setEnabled(True)
    
    def on_query_result(self, results, combined_sql, error, total_time_ms):
        """查询结果回调"""
        self.progress_bar.setVisible(False)

        # 获取当前连接名称
        connection_name = "unknown"
        for name, connector in self.active_connectors.items():
            if connector == self.current_connector:
                connection_name = name
                break

        if error:
            # 不使用弹窗，改为在状态栏和结果区域显示错误
            self.status_bar.showMessage(self.tr('msg_query_failed'))

            # 在结果区域显示错误信息
            self.result_tabs.clear()
            error_tab = QWidget()
            error_layout = QVBoxLayout(error_tab)

            # 标题和复制按钮
            header_layout = QHBoxLayout()
            error_label = QLabel(self.tr('sql_execution_failed'))
            error_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #d32f2f; padding: 10px;")
            header_layout.addWidget(error_label)
            header_layout.addStretch()

            # 复制按钮
            copy_btn = QPushButton("📋 " + self.tr('copy_error'))
            copy_btn.setStyleSheet("""
                QPushButton {
                    background-color: #f44336;
                    color: white;
                    border: none;
                    padding: 8px 16px;
                    border-radius: 4px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #d32f2f;
                }
            """)
            copy_btn.clicked.connect(lambda: self.copy_to_clipboard(error))
            header_layout.addWidget(copy_btn)

            error_layout.addLayout(header_layout)

            # 使用 QTextEdit 显示错误，支持语法高亮
            error_text = QTextEdit()
            error_text.setPlainText(error)
            error_text.setReadOnly(True)
            error_text.setStyleSheet(
                "QTextEdit { background-color: #ffebee; color: #c62828; padding: 10px; "
                "font-family: Consolas, monospace; font-size: 11pt; }"
            )
            # 设置字体
            from PyQt5.QtGui import QFont
            font = QFont("Consolas", 11)
            error_text.setFont(font)
            error_layout.addWidget(error_text)

            self.result_tabs.addTab(error_tab, self.tr('error_tab'))

            # 记录失败日志
            self.config_manager.add_query_history(
                connection_name, combined_sql, total_time_ms, 0, 'error', error
            )
            # 错误后也要重置按钮状态
            return

        # 清空之前的标签页
        self.result_tabs.clear()

        # 检查是否有 DDL 操作（需要刷新表列表）
        has_ddl = False
        ddl_keywords = ['CREATE TABLE', 'DROP TABLE', 'ALTER TABLE', 'TRUNCATE TABLE', 'RENAME TABLE']
        for _, _, _, sql, _, _ in results:
            sql_upper = sql.upper()
            if any(keyword in sql_upper for keyword in ddl_keywords):
                has_ddl = True
                break

        # 添加结果标签页并记录每个查询的日志
        total_rows = 0
        for idx, (columns, rows, table_name, sql, exec_time_ms, row_count) in enumerate(results):
            tab = ResultTab(sql, columns, rows, table_name, main_window=self)
            tab_name = f"{table_name or self.tr('query_result', idx + 1, '')} ({row_count} rows, {exec_time_ms}ms)"
            self.result_tabs.addTab(tab, tab_name)
            total_rows += row_count
            
            # 记录每条查询的成功日志
            self.config_manager.add_query_history(
                connection_name, sql, exec_time_ms, row_count, 'success', None
            )

        # 只要有结果集就启用导出按钮（即使返回0行）
        if len(results) > 0:
            self.export_all_action.setEnabled(True)
        
        self.status_bar.showMessage(self.tr('msg_query_complete', len(results), total_rows, total_time_ms))
        
        # 如果执行了 DDL 操作，自动刷新当前连接的表列表
        if has_ddl and connection_name != "未知":
            self.auto_refresh_after_ddl(connection_name)

    def on_query_finished(self):
        """查询完成"""
        self.progress_bar.setVisible(False)

        # 清除当前查询标签页的 worker
        current_query_tab = self.get_current_query_tab()
        if current_query_tab:
            current_query_tab.set_worker(None)

    def get_current_query_tab(self):
        """获取当前激活的查询标签页"""
        if hasattr(self, 'query_tabs') and self.query_tabs.count() > 0:
            current_widget = self.query_tabs.currentWidget()
            # 检查是否是 QueryTab 类型
            if current_widget and hasattr(current_widget, 'set_worker'):
                return current_widget
        return None

    def close_tab(self, index):
        """关闭标签页"""
        self.result_tabs.removeTab(index)
        if self.result_tabs.count() == 0:
            self.export_all_action.setEnabled(False)

    # ==================== SQL 任务管理 ====================
    
    def save_sql_task(self):
        """保存 SQL 任务"""
        # 获取 SQL 编辑器内容
        sql_content = self.sql_editor.toPlainText().strip()
        
        if not sql_content:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_sql_editor_empty_cannot_save_task'))
            return
        
        # 获取当前连接名称
        connection_name = None
        for name, connector in self.active_connectors.items():
            if connector == self.current_connector:
                connection_name = name
                break
        
        # 打开保存任务对话框
        dialog = SaveTaskDialog(self, sql_content)
        if dialog.exec_() == QDialog.Accepted:
            task_data = dialog.get_task_data()
            
            # 保存到数据库
            success = self.config_manager.save_sql_task(
                task_data['task_name'],
                task_data['sql_content'],
                task_data['description'],
                connection_name
            )
            
            if success:
                self.load_tasks()
                self.status_bar.showMessage(self.tr('msg_sql_task_saved', task_data['task_name']))
            else:
                QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_save_sql_task_failed'))
    
    def load_sql_task(self, task_name: str):
        """加载 SQL 任务到编辑器"""
        task = self.config_manager.get_sql_task(task_name)
        if task:
            self.sql_editor.setPlainText(task['sql_content'])
            self.status_bar.showMessage(self.tr('msg_task_loaded', task_name))
        else:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_task_not_found', task_name))
    
    # ==================== 常用片段管理 ====================
    
    def insert_snippet(self):
        """插入选中的常用片段到 SQL 编辑器"""
        snippet_content = self.snippet_combo.currentData()
        
        if not snippet_content:
            self.status_bar.showMessage(self.tr('msg_select_snippet_first'))
            return
        
        # 获取当前光标位置
        cursor = self.sql_editor.textCursor()
        
        # 插入片段内容
        cursor.insertText(snippet_content)
        
        # 重置下拉框选择
        self.snippet_combo.setCurrentIndex(0)
        
        self.status_bar.showMessage(self.tr('msg_snippet_inserted'))
    
    def open_file_import(self):
        """打开文件导入对话框"""
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
            return
        
        dialog = FileImportDialog(self, self.current_connector, self.language_manager)
        if dialog.exec_() == QDialog.Accepted:
            # 刷新数据库对象树
            current_conn_name = self._get_active_connection_name(self.current_connector)
            if current_conn_name:
                root = self.conn_tree.invisibleRootItem()
                for i in range(root.childCount()):
                    child = root.child(i)
                    child_data = child.data(0, Qt.UserRole)
                    if child_data and child_data.get('name') == current_conn_name:
                        self.load_database_objects(child, current_conn_name)
                        break
            self.status_bar.showMessage(self.tr('msg_file_import_done'))
    
    def manage_snippets(self):
        """管理常用片段"""
        dialog = ManageSnippetsDialog(self, self.config_manager)
        if dialog.exec_() == QDialog.Accepted:
            # 重新加载片段列表
            self.load_snippets()
            self.status_bar.showMessage(self.tr('msg_snippet_list_updated'))

    def manage_sql_tasks(self):
        """管理 SQL 任务"""
        dialog = ManageTasksDialog(self, self.config_manager)
        if dialog.exec_() == QDialog.Accepted:
            # 检查是否有任务要加载
            if hasattr(dialog, 'task_to_load') and dialog.task_to_load:
                self.load_task_to_editor(dialog.task_to_load)
            else:
                # 只是删除或查看，重新加载任务列表
                self.load_tasks()

    def load_task_to_editor(self, task_data):
        """加载任务到编辑器"""
        current_tab = self.get_current_query_tab()
        if current_tab and hasattr(current_tab, 'sql_editor'):
            current_tab.set_sql_text(task_data.get('sql_content', ''))
            self.status_bar.showMessage(self.tr('msg_task_loaded', task_data.get('task_name', '')))

    def load_tasks(self):
        """加载任务列表到所有查询标签页"""
        tasks = self.config_manager.get_all_sql_tasks()

        for i in range(self.query_tabs.count()):
            tab = self.query_tabs.widget(i)
            if hasattr(tab, 'load_tasks'):
                tab.load_tasks(tasks)

        self.status_bar.showMessage(self.tr('msg_task_list_updated'))

    def show_find_replace(self):
        """显示查找替换对话框"""
        current_tab = self.get_current_query_tab()
        if current_tab:
            if not self.find_replace_dialog:
                self.find_replace_dialog = FindReplaceDialog(self, current_tab.sql_editor)
            else:
                # 更新编辑器引用
                self.find_replace_dialog.editor = current_tab.sql_editor
            
            self.find_replace_dialog.show_dialog()
    
    def new_query_tab(self):
        """新建查询标签页"""
        tab_count = self.query_tabs.count()
        tab_name = self.tr('query_tab_title', tab_count + 1)
        
        query_tab = QueryTab(tab_name, self)
        query_tab.title_index = tab_count + 1
        query_tab.execute_requested.connect(self.execute_query_from_tab)
        query_tab.set_result_tabs(self.result_tabs)
        
        # 加载片段列表
        snippets = self.config_manager.get_all_snippets()
        query_tab.load_snippets(snippets)
        
        # 加载任务列表
        tasks = self.config_manager.get_all_sql_tasks()
        query_tab.load_tasks(tasks)
        
        # 更新连接状态
        if self.current_connector and self.current_connector.is_connected():
            conn_name = self._get_active_connection_name(self.current_connector)
            query_tab.connection_name = conn_name
            if conn_name:
                query_tab.update_connection_status(self._build_connection_status_text(conn_name))
            else:
                query_tab.update_connection_status(self.tr('status_connected_simple'))
        
        index = self.query_tabs.addTab(query_tab, tab_name)
        self.query_tabs.setCurrentIndex(index)
        
        # 更新 sql_editor 引用以保持兼容性
        self.sql_editor = query_tab.sql_editor
        
        return query_tab
    
    def close_query_tab(self, index):
        """关闭查询标签页"""
        if self.query_tabs.count() <= 1:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_at_least_one_query_tab'))
            return
        
        self.query_tabs.removeTab(index)
        
        # 更新 sql_editor 引用
        current_tab = self.get_current_query_tab()
        if current_tab:
            self.sql_editor = current_tab.sql_editor
    
    def get_current_query_tab(self):
        """获取当前查询标签页"""
        current_widget = self.query_tabs.currentWidget()
        if isinstance(current_widget, QueryTab):
            return current_widget
        return None

    def on_query_tab_changed(self, index: int):
        widget = self.query_tabs.widget(index) if hasattr(self, 'query_tabs') else None
        if isinstance(widget, QueryTab):
            self.sql_editor = widget.sql_editor
            self.activate_query_tab_connection(widget, show_message=False)

    def activate_query_tab_connection(self, query_tab: QueryTab, show_message: bool = True) -> bool:
        if not query_tab:
            return False

        conn_name = getattr(query_tab, 'connection_name', None)
        if conn_name:
            if conn_name not in self.active_connectors:
                if show_message:
                    QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', conn_name))
                query_tab.update_connection_status(self.tr('status_not_connected'))
                return False

            self.current_connector = self.active_connectors[conn_name]
            ok = self.ensure_connection_alive(conn_name, show_message=show_message)
            if ok:
                query_tab.update_connection_status(self._build_connection_status_text(conn_name))
            return ok

        if self.current_connector:
            current_name = self._get_active_connection_name(self.current_connector)
            if current_name:
                query_tab.connection_name = current_name
                ok = self.ensure_connection_alive(current_name, show_message=show_message)
                if ok:
                    query_tab.update_connection_status(self._build_connection_status_text(current_name))
                return ok

        if show_message:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_connection'))
        query_tab.update_connection_status(self.tr('status_not_connected'))
        return False

    def ensure_connection_alive(self, connection_name: str, show_message: bool = True) -> bool:
        if connection_name not in self.active_connectors:
            return False

        connector = self.active_connectors[connection_name]

        try:
            if hasattr(connector, 'is_connected') and connector.is_connected():
                conn = connector.get_connection() if hasattr(connector, 'get_connection') else None
                if conn and hasattr(conn, 'ping'):
                    try:
                        conn.ping(reconnect=True)
                        return True
                    except Exception:
                        pass
                else:
                    return True
        except Exception:
            pass

        try:
            success, message = connector.connect()
        except Exception as e:
            success, message = False, str(e)

        if success:
            if show_message:
                self.status_bar.showMessage(self.tr('msg_reconnected', connection_name))
            self._sync_connection_status_ui(connection_name)
            return True

        self._mark_connection_inactive(connection_name)
        if show_message:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_lost_reconnect_failed', message))
        return False

    def _mark_connection_inactive(self, connection_name: str):
        connector = self.active_connectors.get(connection_name)
        if connector:
            try:
                connector.disconnect()
            except Exception:
                pass
            del self.active_connectors[connection_name]

        root = self.conn_tree.invisibleRootItem() if hasattr(self, 'conn_tree') else None
        if root:
            for i in range(root.childCount()):
                child = root.child(i)
                child_data = child.data(0, Qt.UserRole)
                if child_data and child_data.get('name') == connection_name:
                    child.setText(0, connection_name)
                    child.takeChildren()
                    placeholder = QTreeWidgetItem(child)
                    placeholder.setText(0, self.tr('loading'))
                    placeholder.setData(0, Qt.UserRole, {'type': 'placeholder'})
                    break

        if self.current_connector == connector:
            self.current_connector = None

        if hasattr(self, 'connection_status') and self.connection_status:
            self.connection_status.setText(self.tr('status_not_connected'))
            self.connection_status.setStyleSheet(
                "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
            )

    def _get_active_connection_name(self, connector) -> str:
        for name, active in self.active_connectors.items():
            if active == connector:
                return name
        return ""

    def _build_connection_status_text(self, connection_name: str) -> str:
        config = self.connections.get(connection_name, {})
        db_type = config.get('db_type', '')

        if db_type in ['MySQL', 'StarRocks', 'PostgreSQL']:
            db_name = config.get('database', '')
            host = config.get('host', '')
            port = config.get('port', '')
            if db_name:
                return self.tr('status_connected_to_db', db_name, host, port)
            return self.tr('status_connected_to', f"{host}:{port}")

        database = config.get('database', '')
        if db_type and database:
            return self.tr('status_connected_db_type', db_type, Path(database).name)
        if db_type:
            return self.tr('status_connected_to', db_type)
        return self.tr('status_connected_simple')

    def _sync_connection_status_ui(self, connection_name: str):
        if hasattr(self, 'connection_status') and self.connection_status:
            self.connection_status.setText(self._build_connection_status_text(connection_name))
            self.connection_status.setStyleSheet(
                "QLabel { background-color: #d4edda; color: #155724; padding: 5px; border-radius: 3px; font-weight: bold; }"
            )

        current_query_tab = self.get_current_query_tab()
        if current_query_tab and getattr(current_query_tab, 'connection_name', None) == connection_name:
            current_query_tab.update_connection_status(self._build_connection_status_text(connection_name))

    def _get_selected_database_context(self):
        if not hasattr(self, 'conn_tree') or not self.conn_tree:
            return None, None

        item = self.conn_tree.currentItem()
        if not item:
            return None, None

        data = item.data(0, Qt.UserRole)
        if not data or not isinstance(data, dict):
            return None, None

        item_type = data.get('type')
        if item_type == 'database':
            return data.get('connection'), data.get('name')
        if item_type in ['table', 'view']:
            return data.get('connection'), data.get('database')
        return None, None

    def _apply_selected_database_for_query_tab(self, query_tab: QueryTab, show_message: bool = True) -> bool:
        if not query_tab:
            return True

        connection_name = getattr(query_tab, 'connection_name', None) or self._get_active_connection_name(self.current_connector)
        if not connection_name:
            return True

        selected_conn, selected_db = self._get_selected_database_context()
        db_name = None
        if selected_conn == connection_name and selected_db:
            db_name = selected_db
        if not db_name:
            db_name = self.last_selected_database_by_connection.get(connection_name)

        if not db_name:
            return True

        if connection_name not in self.active_connectors:
            if show_message:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_connection_not_active', connection_name))
            return False

        connector = self.active_connectors[connection_name]
        db_type = connector.get_database_type() if hasattr(connector, 'get_database_type') else "MySQL"
        if db_type not in ['MySQL', 'StarRocks']:
            return True

        ok = self.ensure_connection_alive(connection_name, show_message=show_message)
        if not ok:
            return False

        connection = connector.get_connection()
        if not connection:
            if show_message:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_get_connection_handle_failed', connection_name))
            return False

        try:
            if hasattr(connection, 'select_db'):
                connection.select_db(db_name)
            else:
                cursor = connection.cursor()
                cursor.execute(f"USE {self.escape_identifier(db_name)}")
                cursor.close()
        except Exception as e:
            if show_message:
                QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_switch_database_failed', db_name, str(e)))
            return False

        if hasattr(connector, 'config') and isinstance(connector.config, dict):
            connector.config['database'] = db_name
        setattr(connector, '_database', db_name)
        self.last_selected_database_by_connection[connection_name] = db_name
        return True
    
    def show_query_tab_context_menu(self, pos):
        """显示查询标签页右键菜单"""
        tab_bar = self.query_tabs.tabBar()
        index = tab_bar.tabAt(pos)
        
        if index < 0:
            return
        
        menu = QMenu(self)
        
        rename_action = QAction(self.tr('tab_rename'), self)
        rename_action.triggered.connect(lambda: self.rename_query_tab(index))
        menu.addAction(rename_action)
        
        menu.addSeparator()
        
        close_action = QAction(self.tr('tab_close'), self)
        close_action.triggered.connect(lambda: self.close_query_tab(index))
        menu.addAction(close_action)
        
        close_others_action = QAction(self.tr('tab_close_others'), self)
        close_others_action.triggered.connect(lambda: self.close_other_query_tabs(index))
        menu.addAction(close_others_action)
        
        close_all_action = QAction(self.tr('tab_close_all'), self)
        close_all_action.triggered.connect(self.close_all_query_tabs)
        menu.addAction(close_all_action)
        
        menu.exec_(tab_bar.mapToGlobal(pos))
    
    def rename_query_tab(self, index):
        """重命名查询标签页"""
        old_name = self.query_tabs.tabText(index)
        new_name, ok = QInputDialog.getText(
            self, self.tr('tab_rename_title'), self.tr('tab_rename_prompt'), 
            QLineEdit.Normal, old_name
        )
        
        if ok and new_name:
            self.query_tabs.setTabText(index, new_name)
            widget = self.query_tabs.widget(index)
            if isinstance(widget, QueryTab):
                widget.auto_title = False
    
    def close_other_query_tabs(self, keep_index):
        """关闭其他查询标签页"""
        if self.query_tabs.count() <= 1:
            return
        
        # 从后往前删除，避免索引变化
        for i in range(self.query_tabs.count() - 1, -1, -1):
            if i != keep_index:
                self.query_tabs.removeTab(i)
    
    def close_all_query_tabs(self):
        """关闭所有查询标签页"""
        reply = QMessageBox.question(
            self, self.tr('dialog_confirm'), self.tr('confirm_close_all_tabs'),
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # 保留一个
            while self.query_tabs.count() > 1:
                self.query_tabs.removeTab(self.query_tabs.count() - 1)
            
            # 清空第一个标签页的内容
            first_tab = self.get_current_query_tab()
            if first_tab:
                first_tab.set_sql_text("")
    
    def execute_query_from_tab(self, query_tab, sql_text):
        """从标签页执行查询"""
        # 使用现有的执行逻辑
        self.sql_editor = query_tab.sql_editor  # 临时设置
        self.execute_queries()
    
    def insert_snippet_to_tab(self, query_tab):
        """向指定标签页插入片段"""
        index = query_tab.snippet_combo.currentIndex()
        if index <= 0:
            return
        
        data = query_tab.snippet_combo.itemData(index)
        if not data:
            return
        
        snippet_id, snippet_content = data
        
        cursor = query_tab.sql_editor.textCursor()
        cursor.insertText(snippet_content)
        
        query_tab.snippet_combo.setCurrentIndex(0)
        self.status_bar.showMessage(self.tr('msg_snippet_inserted'))
    
    def save_sql_task_from_tab(self, query_tab):
        """从标签页保存 SQL 任务"""
        sql_text = query_tab.get_sql_text().strip()
        if not sql_text:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_sql_content_empty'))
            return
        
        # 使用现有的保存任务对话框
        dialog = SaveTaskDialog(self, sql_text)
        if dialog.exec_() == QDialog.Accepted:
            task_data = dialog.get_task_data()
            
            conn_name = None
            if self.current_connector:
                conn_name = getattr(self.current_connector, 'connection_name', None)
            
            success = self.config_manager.save_sql_task(
                task_data['task_name'],
                task_data['sql_content'],
                task_data.get('description'),
                conn_name
            )
            
            if success:
                self.load_tasks()
                self.status_bar.showMessage(self.tr('msg_sql_task_saved', task_data['task_name']))
            else:
                QMessageBox.warning(self, self.tr('dialog_error'), self.tr('msg_save_sql_task_failed'))
    
    # ==================== 批量导出 ====================

    def export_all_results(self):
        """导出所有结果集"""
        if self.result_tabs.count() == 0:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_exportable_results'))
            return

        # 选择输出目录
        dir_path = QFileDialog.getExistingDirectory(self, self.tr('file_dialog_select_output_dir'))
        if not dir_path:
            return

        try:
            export_count = 0
            for idx in range(self.result_tabs.count()):
                tab = self.result_tabs.widget(idx)
                if isinstance(tab, ResultTab):
                    table_name = tab.table_input.text().strip()
                    if not table_name:
                        table_name = f"query_result_{idx + 1}"

                    # 获取数据
                    columns = [tab.table.horizontalHeaderItem(i).text() for i in range(tab.table.columnCount())]
                    rows = []
                    for row in range(tab.table.rowCount()):
                        row_data = []
                        for col in range(tab.table.columnCount()):
                            value = tab.table.item(row, col).text()
                            row_data.append(None if value == "NULL" else value)
                        rows.append(tuple(row_data))

                    # 生成 SQL
                    generator = InsertSQLGenerator(table_name, columns)
                    sql = generator.generate_insert_sql(rows)

                    # 写入文件
                    file_path = Path(dir_path) / f"{table_name}.sql"
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(f"-- Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write(f"-- Rows: {len(rows)}\n\n")
                        f.write(sql)

                    export_count += 1

            self.status_bar.showMessage(self.tr('msg_export_all_done', export_count, dir_path))

        except Exception as e:
            QMessageBox.critical(self, self.tr('dialog_error'), self.tr('msg_export_failed', str(e)))

    # ==================== 键盘快捷键 ====================

    def keyPressEvent(self, event):
        """处理键盘事件"""
        if event.key() == Qt.Key_F5:
            current_tab = self.get_current_query_tab()
            if current_tab and hasattr(current_tab, 'execute_btn') and current_tab.execute_btn.isEnabled():
                self.execute_queries()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        """窗口关闭事件"""
        for name, connector in list(self.active_connectors.items()):
            try:
                connector.disconnect()
            except Exception:
                pass
        self.active_connectors.clear()
        self.current_connector = None
        event.accept()


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 设置应用程序图标
    try:
        icon_path = get_resource_path('icon.ico')
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))
    except Exception:
        pass  # 静默失败,使用默认图标
    
    # 应用 SQLiteStudio 风格主题
    app.setStyleSheet("""
        /* ========== 全局样式 ========== */
        QWidget {
            background-color: #ffffff;
            color: #333333;
            font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            font-size: 12px;
        }

        /* ========== 主窗口 ========== */
        QMainWindow {
            background-color: #f0f0f0;
        }

        /* ========== 菜单栏 ========== */
        QMenuBar {
            background-color: #f0f0f0;
            color: #333333;
            border-bottom: 1px solid #c0c0c0;
            padding: 2px;
        }
        QMenuBar::item {
            background-color: transparent;
            padding: 4px 8px;
        }
        QMenuBar::item:selected {
            background-color: #e0e0e0;
        }
        QMenuBar::item:pressed {
            background-color: #d0d0d0;
        }

        /* ========== 菜单 ========== */
        QMenu {
            background-color: #ffffff;
            color: #333333;
            border: 1px solid #c0c0c0;
            padding: 2px;
        }
        QMenu::item {
            padding: 4px 20px;
        }
        QMenu::item:selected {
            background-color: #c0c0c0;
            color: #333333;
        }

        /* ========== 工具栏 ========== */
        QToolBar {
            background-color: #e8e8e8;
            border: 1px solid #c0c0c0;
            spacing: 2px;
            padding: 2px;
        }
        QToolButton {
            background-color: #e0e0e0;
            color: #333333;
            border: 1px solid #c0c0c0;
            border-radius: 2px;
            padding: 4px 8px;
            margin: 1px;
        }
        QToolButton:hover {
            background-color: #d0d0d0;
            border-color: #a0a0a0;
        }
        QToolButton:pressed {
            background-color: #c0c0c0;
        }

        /* ========== 按钮 ========== */
        QPushButton {
            background-color: #d8d8d8;
            color: #333333;
            border: 1px solid #a0a0a0;
            border-radius: 3px;
            padding: 4px 12px;
            font-weight: normal;
        }
        QPushButton:hover {
            background-color: #c8c8c8;
            border-color: #808080;
        }
        QPushButton:pressed {
            background-color: #b8b8b8;
        }
        QPushButton:disabled {
            background-color: #e8e8e8;
            color: #999999;
            border-color: #d0d0d0;
        }

        /* ========== 输入框 ========== */
        QLineEdit, QTextEdit, QPlainTextEdit {
            background-color: #ffffff;
            color: #333333;
            border: 1px solid #a0a0a0;
            border-radius: 2px;
            padding: 3px 5px;
            selection-background-color: #b8b8b8;
            selection-color: #333333;
        }
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
            border: 1px solid #808080;
        }

        /* ========== 下拉框 ========== */
        QComboBox {
            background-color: #ffffff;
            color: #333333;
            border: 1px solid #a0a0a0;
            border-radius: 2px;
            padding: 3px 5px;
        }
        QComboBox:hover {
            border: 1px solid #808080;
        }
        QComboBox::drop-down {
            border: none;
            width: 16px;
        }
        QComboBox QAbstractItemView {
            background-color: #ffffff;
            color: #333333;
            border: 1px solid #a0a0a0;
            selection-background-color: #c0c0c0;
            selection-color: #333333;
        }

        /* ========== 树形控件（左侧导航栏） ========== */
        QTreeWidget {
            background-color: #f0f0f0;
            color: #333333;
            border: 1px solid #c0c0c0;
            outline: 0;
        }
        QTreeWidget::item {
            padding: 3px 5px;
            border-radius: 2px;
        }
        QTreeWidget::item:hover {
            background-color: #e8e8e8;
        }
        QTreeWidget::item:selected {
            background-color: #b8b8b8;
            color: #333333;
        }
        QTreeWidget:focus {
            border: 1px solid #808080;
        }

        /* ========== 表格 ========== */
        QTableWidget {
            background-color: #ffffff;
            color: #333333;
            gridline-color: #d0d0d0;
            border: 1px solid #a0a0a0;
        }
        QTableWidget::item {
            padding: 3px;
            border: 1px solid #e8e8e8;
        }
        QTableWidget::item:selected {
            background-color: #b8b8b8;
            color: #333333;
        }
        QHeaderView::section {
            background-color: #e8e8e8;
            color: #333333;
            border: 1px solid #c0c0c0;
            padding: 4px;
            font-weight: bold;
        }

        /* ========== 标签页 ========== */
        QTabWidget::pane {
            border: 1px solid #a0a0a0;
            background-color: #ffffff;
        }
        QTabBar::tab {
            background-color: #e8e8e8;
            color: #333333;
            border: 1px solid #c0c0c0;
            border-bottom: none;
            border-top-left-radius: 3px;
            border-top-right-radius: 3px;
            padding: 5px 12px;
            margin-right: 1px;
        }
        QTabBar::tab:selected {
            background-color: #ffffff;
            color: #333333;
            border-bottom: 1px solid #ffffff;
        }
        QTabBar::tab:hover {
            background-color: #d8d8d8;
        }

        /* ========== 滚动条 ========== */
        QScrollBar:vertical {
            background-color: #f0f0f0;
            width: 14px;
            border: 1px solid #c0c0c0;
        }
        QScrollBar::handle:vertical {
            background-color: #c0c0c0;
            min-height: 20px;
            border-radius: 2px;
            margin: 2px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #a0a0a0;
        }
        QScrollBar:horizontal {
            background-color: #f0f0f0;
            height: 14px;
            border: 1px solid #c0c0c0;
        }
        QScrollBar::handle:horizontal {
            background-color: #c0c0c0;
            min-width: 20px;
            border-radius: 2px;
            margin: 2px;
        }
        QScrollBar::handle:horizontal:hover {
            background-color: #a0a0a0;
        }
        QScrollBar::add-line, QScrollBar::sub-line {
            border: none;
            background: none;
        }

        /* ========== 状态栏 ========== */
        QStatusBar {
            background-color: #e8e8e8;
            color: #333333;
            border-top: 1px solid #c0c0c0;
        }

        /* ========== 分割器 ========== */
        QSplitter::handle {
            background-color: #c0c0c0;
        }
        QSplitter::handle:hover {
            background-color: #808080;
        }

        /* ========== 对话框 ========== */
        QDialog {
            background-color: #f0f0f0;
        }

        /* ========== 标签 ========== */
        QLabel {
            color: #333333;
        }

        /* ========== 复选框 ========== */
        QCheckBox {
            color: #333333;
            spacing: 5px;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            border: 1px solid #a0a0a0;
            border-radius: 2px;
            background-color: #ffffff;
        }
        QCheckBox::indicator:checked {
            background-color: #808080;
            border-color: #808080;
        }

        /* ========== 进度条 ========== */
        QProgressBar {
            background-color: #e8e8e8;
            border: 1px solid #a0a0a0;
            border-radius: 2px;
            text-align: center;
            color: #333333;
        }
        QProgressBar::chunk {
            background-color: #909090;
        }
    """)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
