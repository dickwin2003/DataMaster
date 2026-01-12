"""
主窗口 GUI - Navicat 风格
左侧：数据源连接管理
右侧：SQL 编辑器 + 多结果集展示
"""
import sys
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

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.db_connector import MySQLConnector
from core.db_connector_starrocks import StarRocksConnector
from core.db_connector_sqlite import SQLiteConnector
from core.db_connector_duckdb import DuckDBConnector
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
    """带行号的 SQL 编辑器"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.line_number_area = LineNumberArea(self)
        
        # 连接信号
        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.cursorPositionChanged.connect(self.highlight_current_line)
        
        self.update_line_number_area_width(0)
        self.highlight_current_line()
    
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
        self.connection_data = connection_data or {}
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("连接配置")
        self.setModal(True)
        self.resize(400, 350)

        layout = QFormLayout()

        # 连接名称
        self.name_input = QLineEdit(self.connection_data.get('name', ''))
        layout.addRow("连接名称:", self.name_input)

        # 数据库类型
        self.db_type_combo = QComboBox()
        self.db_type_combo.addItems(["MySQL", "StarRocks", "SQLite", "DuckDB"])
        current_type = self.connection_data.get('db_type', 'MySQL')
        self.db_type_combo.setCurrentText(current_type)
        self.db_type_combo.currentTextChanged.connect(self.on_db_type_changed)
        layout.addRow("数据库类型:", self.db_type_combo)

        # 主机（仅网络数据库）
        self.host_label = QLabel("主机:")
        self.host_input = QLineEdit(self.connection_data.get('host', 'localhost'))
        layout.addRow(self.host_label, self.host_input)

        # 端口（仅网络数据库）
        self.port_label = QLabel("端口:")
        self.port_input = QLineEdit(str(self.connection_data.get('port', 3306)))
        layout.addRow(self.port_label, self.port_input)

        # 用户名（仅网络数据库）
        self.user_label = QLabel("用户名:")
        self.user_input = QLineEdit(self.connection_data.get('user', ''))
        layout.addRow(self.user_label, self.user_input)

        # 密码（仅网络数据库）
        self.password_label = QLabel("密码:")
        self.password_input = QLineEdit(self.connection_data.get('password', ''))
        self.password_input.setEchoMode(QLineEdit.Password)
        layout.addRow(self.password_label, self.password_input)

        # 数据库名称/文件路径
        self.database_label = QLabel("数据库:")
        self.database_input = QLineEdit(self.connection_data.get('database', ''))
        layout.addRow(self.database_label, self.database_input)
        
        # 文件浏览按钮（仅文件数据库）
        self.browse_label = QLabel("数据库文件:")
        self.browse_btn = QPushButton("浏览...")
        self.browse_btn.clicked.connect(self.browse_file)
        layout.addRow(self.browse_label, self.browse_btn)

        # 按钮
        buttons = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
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
        is_network_db = db_type in ["MySQL", "StarRocks"]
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
            self.database_label.setText("数据库路径:")
            if db_type == "DuckDB":
                self.database_input.setPlaceholderText("输入 :memory: 使用内存数据库，或指定 .duckdb 文件路径")
            else:
                self.database_input.setPlaceholderText("选择数据库文件路径")
        else:
            self.database_label.setText("数据库 (可选):")
            self.database_input.setPlaceholderText("留空则连接后显示所有数据库")
        
        # 更新默认端口
        if db_type == "MySQL":
            if not self.connection_data.get('port'):
                self.port_input.setText("3306")
        elif db_type == "StarRocks":
            if not self.connection_data.get('port'):
                self.port_input.setText("9030")
    
    def browse_file(self):
        """浏览文件"""
        db_type = self.db_type_combo.currentText()
        if db_type == "SQLite":
            file_path, _ = QFileDialog.getOpenFileName(
                self, "选择 SQLite 数据库文件", "", "SQLite 数据库 (*.db *.sqlite *.sqlite3);;所有文件 (*)"
            )
        elif db_type == "DuckDB":
            # 提示用户选择或创建 DuckDB 数据库文件
            file_path, _ = QFileDialog.getSaveFileName(
                self, "选择或创建 DuckDB 数据库文件 (不是 Excel 文件!)", "", 
                "DuckDB 数据库 (*.duckdb);;所有文件 (*)"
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
        if db_type in ["MySQL", "StarRocks"]:
            data.update({
                'host': self.host_input.text().strip(),
                'port': int(self.port_input.text().strip()) if self.port_input.text().strip().isdigit() else 3306,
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
        self.init_ui()
        
        # 设置为工具窗口样式
        self.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint)
    
    def init_ui(self):
        self.setWindowTitle("查找和替换")
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 查找区域
        find_layout = QHBoxLayout()
        find_layout.addWidget(QLabel("查找:"))
        self.find_input = QLineEdit()
        self.find_input.setMinimumWidth(300)
        self.find_input.returnPressed.connect(self.find_next)
        find_layout.addWidget(self.find_input)
        layout.addLayout(find_layout)
        
        # 替换区域
        replace_layout = QHBoxLayout()
        replace_layout.addWidget(QLabel("替换:"))
        self.replace_input = QLineEdit()
        self.replace_input.setMinimumWidth(300)
        replace_layout.addWidget(self.replace_input)
        layout.addLayout(replace_layout)
        
        # 选项
        options_layout = QHBoxLayout()
        self.case_sensitive_cb = QCheckBox("区分大小写")
        self.whole_word_cb = QCheckBox("全字匹配")
        options_layout.addWidget(self.case_sensitive_cb)
        options_layout.addWidget(self.whole_word_cb)
        options_layout.addStretch()
        layout.addLayout(options_layout)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        
        find_next_btn = QPushButton("查找下一个")
        find_next_btn.clicked.connect(self.find_next)
        button_layout.addWidget(find_next_btn)
        
        find_prev_btn = QPushButton("查找上一个")
        find_prev_btn.clicked.connect(self.find_previous)
        button_layout.addWidget(find_prev_btn)
        
        replace_btn = QPushButton("替换")
        replace_btn.clicked.connect(self.replace_current)
        button_layout.addWidget(replace_btn)
        
        replace_all_btn = QPushButton("全部替换")
        replace_all_btn.clicked.connect(self.replace_all)
        button_layout.addWidget(replace_all_btn)
        
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)
        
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
            self.status_label.setText("请输入查找内容")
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
                self.status_label.setText(f"未找到 '{search_text}'")
                return
            else:
                self.status_label.setText("已到达文档末尾，从头开始")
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
            self.status_label.setText("请输入查找内容")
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
                self.status_label.setText(f"未找到 '{search_text}'")
                return
            else:
                self.status_label.setText("已到达文档开头，从末尾开始")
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
            self.status_label.setText("请输入查找内容")
            return
        
        cursor = self.editor.textCursor()
        if cursor.hasSelection() and cursor.selectedText() == search_text:
            cursor.insertText(replace_text)
            self.status_label.setText("已替换 1 处")
            # 查找下一个
            self.find_next()
        else:
            self.status_label.setText("请先查找要替换的文本")
    
    def replace_all(self):
        """替换所有匹配项"""
        if not self.editor:
            return
        
        search_text = self.find_input.text()
        replace_text = self.replace_input.text()
        
        if not search_text:
            self.status_label.setText("请输入查找内容")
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
            self.status_label.setText(f"已替换 {count} 处")
        else:
            self.status_label.setText(f"未找到 '{search_text}'")
    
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
        self.config_manager = config_manager
        self.init_ui()
        self.load_snippets()
    
    def init_ui(self):
        self.setWindowTitle("管理常用片段")
        self.setModal(True)
        self.resize(700, 500)
        
        layout = QVBoxLayout()
        
        # 片段列表
        list_layout = QHBoxLayout()
        
        self.snippet_table = QTableWidget()
        self.snippet_table.setColumnCount(4)
        self.snippet_table.setHorizontalHeaderLabels(["名称", "内容", "描述", "分类"])
        self.snippet_table.horizontalHeader().setStretchLastSection(False)
        self.snippet_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.snippet_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.snippet_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.snippet_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        list_layout.addWidget(self.snippet_table)
        
        # 右侧按钮
        btn_layout = QVBoxLayout()
        
        add_btn = QPushButton("➕ 添加")
        add_btn.clicked.connect(self.add_snippet)
        btn_layout.addWidget(add_btn)
        
        delete_btn = QPushButton("🗑 删除")
        delete_btn.clicked.connect(self.delete_snippet)
        btn_layout.addWidget(delete_btn)
        
        btn_layout.addStretch()
        
        list_layout.addLayout(btn_layout)
        layout.addLayout(list_layout)
        
        # 关闭按钮
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
    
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
                self.status_bar.showMessage("✓ 片段已添加")
            else:
                QMessageBox.critical(self, "错误", "添加片段失败")
    
    def delete_snippet(self):
        """删除选中的片段"""
        current_row = self.snippet_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "警告", "请先选择要删除的片段")
            return
        
        snippet_id = self.snippet_table.item(current_row, 0).data(Qt.UserRole)
        snippet_name = self.snippet_table.item(current_row, 0).text()
        
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除片段 '{snippet_name}' 吗？",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            success = self.config_manager.delete_snippet(snippet_id)
            if success:
                self.load_snippets()
                self.status_bar.showMessage("✓ 片段已删除")
            else:
                QMessageBox.critical(self, "错误", "删除片段失败")


class AddSnippetDialog(QDialog):
    """添加片段对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("添加常用片段")
        self.setModal(True)
        self.resize(500, 300)
        
        layout = QFormLayout()
        
        self.name_input = QLineEdit()
        layout.addRow("片段名称:", self.name_input)
        
        self.content_input = QTextEdit()
        self.content_input.setMaximumHeight(100)
        layout.addRow("片段内容:", self.content_input)
        
        self.description_input = QLineEdit()
        layout.addRow("描述:", self.description_input)
        
        self.category_combo = QComboBox()
        self.category_combo.addItems(["date", "condition", "general", "function"])
        layout.addRow("分类:", self.category_combo)
        
        buttons = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        
        layout.addRow(buttons)
        self.setLayout(layout)
    
    def get_data(self):
        return {
            'name': self.name_input.text().strip(),
            'content': self.content_input.toPlainText().strip(),
            'description': self.description_input.text().strip(),
            'category': self.category_combo.currentText()
        }


# ==================== 保存 SQL 任务对话框 ====================
class SaveTaskDialog(QDialog):
    """保存 SQL 任务对话框"""
    
    def __init__(self, parent=None, sql_content="", default_name=""):
        super().__init__(parent)
        self.sql_content = sql_content
        self.default_name = default_name
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("保存 SQL 任务")
        self.setModal(True)
        self.resize(500, 300)
        
        layout = QVBoxLayout()
        
        # 任务名称
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("任务名称:"))
        self.task_name_input = QLineEdit(self.default_name)
        self.task_name_input.setPlaceholderText("留空则使用 SQL 第一行作为任务名")
        name_layout.addWidget(self.task_name_input)
        layout.addLayout(name_layout)
        
        # 描述（可选）
        layout.addWidget(QLabel("描述 (可选):"))
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(80)
        self.description_input.setPlaceholderText("输入任务描述...")
        layout.addWidget(self.description_input)
        
        # SQL 预览
        layout.addWidget(QLabel("SQL 内容预览:"))
        self.sql_preview = QTextEdit()
        self.sql_preview.setPlainText(self.sql_content)
        self.sql_preview.setReadOnly(True)
        layout.addWidget(self.sql_preview)
        
        # 按钮
        buttons = QHBoxLayout()
        save_btn = QPushButton("💾 保存")
        save_btn.clicked.connect(self.accept)
        save_btn.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; font-weight: bold; padding: 8px; }"
            "QPushButton:hover { background-color: #45a049; }"
        )
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        buttons.addStretch()
        
        layout.addLayout(buttons)
        self.setLayout(layout)
    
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
                task_name = "未命名任务"
        
        return {
            'task_name': task_name,
            'description': self.description_input.toPlainText().strip(),
            'sql_content': self.sql_content
        }


# ==================== 结果集标签页 ====================
class ResultTab(QWidget):
    """单个结果集标签页"""

    def __init__(self, sql: str, columns: list, rows: list, table_name: str = ""):
        super().__init__()
        self.sql = sql
        self.table_name = table_name
        self.init_ui(columns, rows)

    def init_ui(self, columns: list, rows: list):
        layout = QVBoxLayout()

        # 工具栏
        toolbar = QHBoxLayout()

        # 表名输入
        toolbar.addWidget(QLabel("目标表名:"))
        self.table_input = QLineEdit(self.table_name)
        toolbar.addWidget(self.table_input)

        # 导出按钮
        export_btn = QPushButton("导出此结果集")
        export_btn.clicked.connect(self.export_current)
        toolbar.addWidget(export_btn)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        # 结果表格 - SQLiteStudio 风格
        self.table = QTableWidget()
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(rows))
        
        # 设置表格样式
        self.table.setShowGrid(True)  # 显示网格线
        self.table.setAlternatingRowColors(True)  # 交替行颜色
        self.table.setStyleSheet("""
            QTableWidget {
                gridline-color: #e0e0e0;
                alternate-background-color: #f9f9f9;
            }
        """)

        # 填充数据
        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                # 使用自定义的 NumericTableWidgetItem 支持数值排序
                item = NumericTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                
                # NULL 值特殊显示
                if value is None:
                    item.setForeground(QColor("#999999"))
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
        count_label = QLabel(f"共 {len(rows)} 行")
        count_label.setAlignment(Qt.AlignRight)
        layout.addWidget(count_label)

        self.setLayout(layout)

    def export_current(self):
        """导出当前结果集"""
        table_name = self.table_input.text().strip()
        if not table_name:
            QMessageBox.warning(self, "警告", "请输入目标表名")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 SQL", f"{table_name}.sql", "SQL 文件 (*.sql);;所有文件 (*)"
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

            self.status_bar.showMessage(f"✓ 导出成功: {file_path} ({len(rows)} 条)")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败: {str(e)}")


# ==================== 导出工作线程 ====================
class QueryWorker(QThread):
    """查询执行工作线程"""
    progress = pyqtSignal(str)
    result_ready = pyqtSignal(list, str, str, int)  # [(columns, rows, table_name, sql, exec_time_ms, row_count), ...], combined_sql, error, total_time_ms
    finished = pyqtSignal()

    def __init__(self, connector, sql_list):
        super().__init__()
        self.connector = connector
        self.sql_list = sql_list  # [(sql, table_name), ...]

    def run(self):
        import time
        results = []
        combined_sql = []
        total_start_time = time.time()

        for idx, (sql, table_name) in enumerate(self.sql_list):
            try:
                self.progress.emit(f"执行第 {idx + 1}/{len(self.sql_list)} 条 SQL...")

                start_time = time.time()
                executor = SQLExecutor(self.connector)
                success, message = executor.execute(sql)
                execution_time_ms = int((time.time() - start_time) * 1000)

                if not success:
                    # 添加详细的错误位置信息
                    error_msg = f"第 {idx + 1} 条 SQL 执行失败:\n\n{message}\n\n出错的 SQL:\n{sql}"
                    self.result_ready.emit([], sql, error_msg, execution_time_ms)
                    return

                columns = executor.fetch_columns()
                rows = executor.fetch_all()
                row_count = len(rows) if rows else 0

                # 判断是否是 DML 操作（INSERT/UPDATE/DELETE）
                sql_upper = sql.strip().upper()
                is_dml = any(sql_upper.startswith(op) for op in ['INSERT', 'UPDATE', 'DELETE', 'REPLACE', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE'])
                
                if is_dml and not columns:
                    # DML/DDL 操作，创建一个特殊的结果集显示执行信息
                    # 从 message 中提取影响行数
                    import re
                    match = re.search(r'影响 (\d+) 行', message)
                    affected_rows = match.group(1) if match else '0'
                    row_count = int(affected_rows)
                    
                    columns = ['操作类型', '影响行数', '执行状态', '执行时间']
                    op_type = sql_upper.split()[0]
                    from datetime import datetime
                    exec_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    rows = [(op_type, affected_rows, '✓ 成功', exec_time)]
                    self.progress.emit(f"SQL {idx + 1} 执行成功，影响 {affected_rows} 行")
                else:
                    # SELECT 查询
                    self.progress.emit(f"查询 {idx + 1} 完成，获取 {row_count} 行")

                results.append((columns, rows, table_name, sql, execution_time_ms, row_count))
                combined_sql.append(sql)

            except Exception as e:
                execution_time_ms = int((time.time() - start_time) * 1000) if 'start_time' in locals() else 0
                # 添加详细的错误位置信息
                error_msg = f"第 {idx + 1} 条 SQL 执行异常:\n\n{str(e)}\n\n出错的 SQL:\n{sql}"
                self.result_ready.emit([], sql, error_msg, execution_time_ms)
                return

        total_time_ms = int((time.time() - total_start_time) * 1000)
        self.result_ready.emit(results, "\n".join(combined_sql), "", total_time_ms)


# ==================== 主窗口 ====================
class MainWindow(QMainWindow):
    """主窗口 - Navicat 风格"""

    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()  # SQLite 配置管理器
        self.connections = {}  # {name: config}
        self.current_connector = None
        self.active_connectors = {}  # {name: connector} - 支持多连接
        self.ai_generator = None
        self.find_replace_dialog = None  # 查找替换对话框

        # 初始化图标
        self.init_icons()

        self.init_ui()
        self.load_connections()
        self.load_snippets()
        self.init_ai_generator()

    @staticmethod
    def escape_identifier(name: str) -> str:
        """
        转义 SQL 标识符（表名、列名等）为反引号格式
        处理包含特殊字符（如连字符、空格等）的标识符

        Args:
            name: 标识符名称

        Returns:
            转义后的标识符
        """
        # 如果已经包含反引号，直接返回
        if name.startswith('`') and name.endswith('`'):
            return name
        # 转义标识符中的反引号（将 ` 替换为 ``）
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
        
        # 数据库 - 蓝色
        self.icon_database = create_database_icon("#2196F3")
        # 系统数据库 - 灰色
        self.icon_database_sys = create_database_icon("#9E9E9E")
        # 表 - 绿色
        self.icon_table = create_table_icon("#4CAF50")
        # 视图 - 橙色
        self.icon_view = create_view_icon("#FF9800")
        # 字段 - 紫色
        self.icon_column = create_column_icon("#9C27B0")
        # 连接 - 深蓝
        self.icon_connection = create_connection_icon("#1976D2")

    def init_ui(self):
        self.setWindowTitle("DataMaster - SQL 编辑器")
        self.resize(1400, 900)
        
        # 应用现代化样式表
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QToolBar {
                background-color: #ffffff;
                border-bottom: 1px solid #e0e0e0;
                spacing: 3px;
                padding: 4px;
            }
            QToolBar QToolButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 5px 10px;
                margin: 2px;
            }
            QToolBar QToolButton:hover {
                background-color: #e8e8e8;
                border: 1px solid #d0d0d0;
            }
            QToolBar QToolButton:pressed {
                background-color: #d0d0d0;
            }
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                padding: 5px;
            }
            QTreeWidget::item {
                padding: 4px;
                border-radius: 3px;
            }
            QTreeWidget::item:hover {
                background-color: #f0f0f0;
            }
            QTreeWidget::item:selected {
                background-color: #0078d4;
                color: white;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #e0e0e0;
                border: 1px solid #d0d0d0;
                selection-background-color: #cce8ff;
                selection-color: #000000;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #f0f0f0;
            }
            QTableWidget::item:selected {
                background-color: #cce8ff;
            }
            QHeaderView::section {
                background-color: #f8f8f8;
                padding: 6px;
                border: none;
                border-right: 1px solid #e0e0e0;
                border-bottom: 1px solid #d0d0d0;
                font-weight: bold;
                color: #333333;
            }
            QHeaderView::section:hover {
                background-color: #e8e8e8;
            }
            QTabWidget::pane {
                border: 1px solid #d0d0d0;
                background-color: #ffffff;
                border-radius: 4px;
            }
            QTabBar::tab {
                background-color: #f0f0f0;
                border: 1px solid #d0d0d0;
                border-bottom: none;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
                border-bottom: 2px solid #0078d4;
            }
            QTabBar::tab:hover:!selected {
                background-color: #e8e8e8;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
            QPushButton:pressed {
                background-color: #004578;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #888888;
            }
            QLineEdit, QTextEdit, QPlainTextEdit {
                background-color: #ffffff;
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                padding: 5px;
            }
            QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
                border: 2px solid #0078d4;
            }
            QStatusBar {
                background-color: #f8f8f8;
                border-top: 1px solid #e0e0e0;
            }
        """)
        
        # 设置窗口图标
        icon_path = Path(__file__).parent.parent.parent / "resources" / "icon.svg"
        if icon_path.exists():
            from PyQt5.QtGui import QIcon
            self.setWindowIcon(QIcon(str(icon_path)))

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

        new_conn_action = QAction("新建连接", self)
        new_conn_action.triggered.connect(self.new_connection)
        toolbar.addAction(new_conn_action)

        edit_conn_action = QAction("编辑连接", self)
        edit_conn_action.triggered.connect(self.edit_connection)
        toolbar.addAction(edit_conn_action)

        delete_conn_action = QAction("删除连接", self)
        delete_conn_action.triggered.connect(self.delete_connection)
        toolbar.addAction(delete_conn_action)

        toolbar.addSeparator()

        self.refresh_action = QAction("刷新", self)
        self.refresh_action.triggered.connect(self.refresh_connections)
        toolbar.addAction(self.refresh_action)

        toolbar.addSeparator()

        self.export_all_action = QAction("导出所有结果", self)
        self.export_all_action.triggered.connect(self.export_all_results)
        self.export_all_action.setEnabled(False)
        toolbar.addAction(self.export_all_action)
        
        toolbar.addSeparator()
        
        # 加载文件（DuckDB）
        self.load_file_action = QAction("📁 加载文件", self)
        self.load_file_action.triggered.connect(self.load_file_to_duckdb)
        self.load_file_action.setEnabled(False)
        self.load_file_action.setToolTip("加载 Excel/CSV/Parquet 文件到 DuckDB")
        toolbar.addAction(self.load_file_action)
        
        toolbar.addSeparator()
        
        # 跨库传输
        cross_db_action = QAction("🔄 跨库传输", self)
        cross_db_action.triggered.connect(self.open_cross_db_transfer)
        cross_db_action.setToolTip("在不同数据库之间传输数据")
        toolbar.addAction(cross_db_action)
        
        toolbar.addSeparator()
        
        # AI 配置
        ai_config_action = QAction("✨ AI 配置", self)
        ai_config_action.triggered.connect(self.open_ai_config)
        toolbar.addAction(ai_config_action)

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
        self.status_bar.showMessage("就绪")

    def create_menu_bar(self):
        """创建菜单栏 - 参考 DBeaver 和 Navicat"""
        menubar = self.menuBar()
        
        # ==================== 文件菜单 ====================
        file_menu = menubar.addMenu("文件(&F)")
        
        new_query_action = QAction("新建查询窗口(&Q)", self)
        new_query_action.setShortcut(QKeySequence("Ctrl+T"))
        new_query_action.triggered.connect(self.new_query_tab)
        file_menu.addAction(new_query_action)
        
        file_menu.addSeparator()
        
        new_conn_action = QAction("新建连接(&N)", self)
        new_conn_action.setShortcut(QKeySequence("Ctrl+N"))
        new_conn_action.triggered.connect(self.new_connection)
        file_menu.addAction(new_conn_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("退出(&X)", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # ==================== 编辑菜单 ====================
        edit_menu = menubar.addMenu("编辑(&E)")
        
        # 查找替换
        find_action = QAction("查找(&F)", self)
        find_action.setShortcut(QKeySequence("Ctrl+F"))
        find_action.triggered.connect(self.show_find_replace)
        edit_menu.addAction(find_action)
        
        replace_action = QAction("替换(&R)", self)
        replace_action.setShortcut(QKeySequence("Ctrl+H"))
        replace_action.triggered.connect(self.show_find_replace)
        edit_menu.addAction(replace_action)
        
        edit_menu.addSeparator()
        
        copy_action = QAction("复制(&C)", self)
        copy_action.setShortcut(QKeySequence.Copy)
        copy_action.triggered.connect(lambda: self.sql_editor.copy())
        edit_menu.addAction(copy_action)
        
        paste_action = QAction("粘贴(&P)", self)
        paste_action.setShortcut(QKeySequence.Paste)
        paste_action.triggered.connect(lambda: self.sql_editor.paste())
        edit_menu.addAction(paste_action)
        
        edit_menu.addSeparator()
        
        select_all_action = QAction("全选(&A)", self)
        select_all_action.setShortcut(QKeySequence.SelectAll)
        select_all_action.triggered.connect(lambda: self.sql_editor.selectAll())
        edit_menu.addAction(select_all_action)
        
        # ==================== 查询菜单 ====================
        query_menu = menubar.addMenu("查询(&Q)")
        
        execute_action = QAction("执行查询(&E)", self)
        execute_action.setShortcut(QKeySequence("F5"))
        execute_action.triggered.connect(self.execute_queries)
        query_menu.addAction(execute_action)
        
        query_menu.addSeparator()
        
        save_task_action = QAction("保存为任务(&S)", self)
        save_task_action.setShortcut(QKeySequence("Ctrl+S"))
        save_task_action.triggered.connect(self.save_sql_task)
        query_menu.addAction(save_task_action)
        
        query_menu.addSeparator()
        
        export_results_action = QAction("导出所有结果(&X)", self)
        export_results_action.triggered.connect(self.export_all_results)
        query_menu.addAction(export_results_action)
        
        # ==================== 数据库菜单 ====================
        database_menu = menubar.addMenu("数据库(&D)")
        
        # 连接管理子菜单
        conn_submenu = database_menu.addMenu("连接管理(&C)")
        
        new_conn_action2 = QAction("新建连接(&N)", self)
        new_conn_action2.triggered.connect(self.new_connection)
        conn_submenu.addAction(new_conn_action2)
        
        edit_conn_action = QAction("编辑连接(&E)", self)
        edit_conn_action.triggered.connect(self.edit_connection)
        conn_submenu.addAction(edit_conn_action)
        
        delete_conn_action = QAction("删除连接(&D)", self)
        delete_conn_action.triggered.connect(self.delete_connection)
        conn_submenu.addAction(delete_conn_action)
        
        conn_submenu.addSeparator()
        
        refresh_conn_action = QAction("刷新连接列表(&R)", self)
        refresh_conn_action.setShortcut(QKeySequence("F5"))
        refresh_conn_action.triggered.connect(self.refresh_connections)
        conn_submenu.addAction(refresh_conn_action)
        
        database_menu.addSeparator()
        
        # 文件导入
        import_file_action = QAction("导入文件(&I)", self)
        import_file_action.triggered.connect(self.open_file_import)
        database_menu.addAction(import_file_action)
        
        # 跨库传输
        cross_db_action = QAction("跨库数据传输(&T)", self)
        cross_db_action.triggered.connect(self.open_cross_db_transfer)
        database_menu.addAction(cross_db_action)
        
        # ==================== 工具菜单 ====================
        tools_menu = menubar.addMenu("工具(&T)")
        
        # 片段管理
        snippet_action = QAction("常用片段管理(&S)", self)
        snippet_action.triggered.connect(self.manage_snippets)
        tools_menu.addAction(snippet_action)
        
        tools_menu.addSeparator()
        
        # AI 配置
        ai_config_action = QAction("AI 配置(&A)", self)
        ai_config_action.triggered.connect(self.open_ai_config)
        tools_menu.addAction(ai_config_action)
        
        # ==================== 帮助菜单 ====================
        help_menu = menubar.addMenu("帮助(&H)")
        
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def create_left_panel(self):
        """创建左侧连接列表面板 - 现代化深色风格"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # 标题
        title_label = QLabel("📊 数据库连接")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #2c3e50;
                padding: 8px 0px;
            }
        """)
        layout.addWidget(title_label)

        # 搜索栏
        search_input = QLineEdit()
        search_input.setPlaceholderText("🔍 搜索连接...")
        layout.addWidget(search_input)

        # 连接树形列表
        self.conn_tree = QTreeWidget()
        self.conn_tree.setHeaderHidden(True)
        self.conn_tree.setColumnCount(1)
        self.conn_tree.itemDoubleClicked.connect(self.on_tree_item_double_clicked)
        self.conn_tree.itemClicked.connect(self.on_tree_item_clicked)
        self.conn_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.conn_tree.customContextMenuRequested.connect(self.show_context_menu)
        self.conn_tree.setAnimated(True)
        
        # 设置缩进
        self.conn_tree.setIndentation(20)
        
        layout.addWidget(self.conn_tree)

        # 底部操作按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        
        add_btn = QPushButton("➕ 新建")
        add_btn.setToolTip("新建数据库连接 (Ctrl+N)")
        add_btn.clicked.connect(self.new_connection)
        btn_layout.addWidget(add_btn)

        refresh_btn = QPushButton("🔄")
        refresh_btn.setToolTip("刷新连接列表")
        refresh_btn.clicked.connect(self.refresh_connections)
        refresh_btn.setFixedWidth(44)
        btn_layout.addWidget(refresh_btn)

        layout.addLayout(btn_layout)

        return panel

    def create_middle_panel(self):
        """创建中间 SQL 编辑和结果区"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 5, 5, 5)

        # 连接状态显示
        self.connection_status = QLabel("⚠ 未连接数据库")
        self.connection_status.setStyleSheet(
            "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
        )
        layout.addWidget(self.connection_status)
        
        # 查询标签页容器
        query_tabs_container = QWidget()
        query_tabs_layout = QVBoxLayout(query_tabs_container)
        query_tabs_layout.setContentsMargins(0, 0, 0, 0)
        
        # 标签页工具栏
        tabs_toolbar = QHBoxLayout()
        tabs_toolbar.addWidget(QLabel("查询窗口:"))
        
        new_query_btn = QPushButton("+ 新建查询")
        new_query_btn.clicked.connect(self.new_query_tab)
        new_query_btn.setStyleSheet("padding: 4px 8px;")
        tabs_toolbar.addWidget(new_query_btn)
        tabs_toolbar.addStretch()
        query_tabs_layout.addLayout(tabs_toolbar)
        
        # 查询标签页
        self.query_tabs = QTabWidget()
        self.query_tabs.setTabsClosable(True)
        self.query_tabs.tabCloseRequested.connect(self.close_query_tab)
        self.query_tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.query_tabs.customContextMenuRequested.connect(self.show_query_tab_context_menu)
        query_tabs_layout.addWidget(self.query_tabs)
        
        # 创建垂直分割器，分隔查询标签页和结果区域
        sql_result_splitter = QSplitter(Qt.Vertical)
        sql_result_splitter.addWidget(query_tabs_container)
        
        # 结果区域 - 必须在创建查询标签页之前初始化
        result_widget = QWidget()
        result_layout = QVBoxLayout(result_widget)
        result_layout.setContentsMargins(0, 0, 0, 0)
        
        result_label = QLabel("查询结果:")
        result_layout.addWidget(result_label)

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
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # 标题区域
        title_widget = QWidget()
        title_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #7c3aed, stop:1 #a855f7);
                border-radius: 8px;
                padding: 12px;
            }
        """)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(4)
        
        title = QLabel("✨ AI 助手")
        title.setStyleSheet("font-weight: bold; font-size: 16px; color: white;")
        
        info_label = QLabel("用自然语言描述查询需求，AI 将自动生成 SQL")
        info_label.setStyleSheet("color: rgba(255, 255, 255, 0.9); font-size: 12px;")
        info_label.setWordWrap(True)
        
        title_layout.addWidget(title)
        title_layout.addWidget(info_label)
        layout.addWidget(title_widget)
        
        # 对话历史区域
        history_label = QLabel("💬 对话历史")
        history_label.setStyleSheet("font-weight: bold; font-size: 13px; color: #374151; margin-top: 5px;")
        layout.addWidget(history_label)
        
        self.ai_history = QTextEdit()
        self.ai_history.setReadOnly(True)
        self.ai_history.setPlaceholderText("对话历史为空...")
        self.ai_history.setStyleSheet("""
            QTextEdit {
                background-color: #ffffff;
                border: 2px solid #e5e7eb;
                border-radius: 8px;
                padding: 12px;
                font-size: 13px;
                line-height: 1.5;
            }
        """)
        layout.addWidget(self.ai_history, 1)
        
        # 输入区域
        input_label = QLabel("✏️ 输入需求")
        input_label.setStyleSheet("font-weight: bold; font-size: 13px; color: #374151; margin-top: 5px;")
        layout.addWidget(input_label)
        
        # 多行输入框
        self.ai_input = QTextEdit()
        self.ai_input.setPlaceholderText(
            "例如：\n"
            "• 查询年龄大于18岁的所有用户\n"
            "• 统计每个部门的员工数量\n"
            "• 查找最近7天的订单记录"
        )
        self.ai_input.setMinimumHeight(90)
        self.ai_input.setMaximumHeight(120)
        self.ai_input.setStyleSheet("""
            QTextEdit {
                background-color: #ffffff;
                border: 2px solid #e5e7eb;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
            }
            QTextEdit:focus {
                border: 2px solid #7c3aed;
            }
        """)
        layout.addWidget(self.ai_input)
        
        # 按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        
        # 清空按钮
        clear_btn = QPushButton("🗑️ 清空")
        clear_btn.clicked.connect(self.clear_ai_history)
        clear_btn.setFixedHeight(40)
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #6b7280;
                border: 2px solid #e5e7eb;
                padding: 0 20px;
                border-radius: 8px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #f9fafb;
                border-color: #d1d5db;
            }
        """)
        btn_layout.addWidget(clear_btn)
        
        # 生成按钮
        self.ai_generate_btn = QPushButton("✨ 生成 SQL")
        self.ai_generate_btn.clicked.connect(self.generate_sql_from_ai)
        self.ai_generate_btn.setFixedHeight(40)
        self.ai_generate_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #7c3aed, stop:1 #a855f7);
                color: white;
                font-weight: 600;
                font-size: 13px;
                padding: 0 24px;
                border-radius: 8px;
                border: none;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #6d28d9, stop:1 #9333ea);
            }
            QPushButton:disabled {
                background-color: #e5e7eb;
                color: #9ca3af;
            }
        """)
        btn_layout.addWidget(self.ai_generate_btn, 1)
        
        layout.addLayout(btn_layout)
        
        return panel

    # ==================== 连接管理 ====================

    def new_connection(self):
        """新建连接"""
        dialog = ConnectionDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_connection_data()
            if not data['name']:
                QMessageBox.warning(self, "警告", "请输入连接名称")
                return

            # 保存到 SQLite 数据库
            if self.config_manager.save_connection(data):
                self.connections[data['name']] = data
                self.refresh_connections()
                self.status_bar.showMessage(f"✓ 连接 '{data['name']}' 已保存")
            else:
                QMessageBox.critical(self, "错误", "保存连接失败")

    def edit_connection(self):
        """编辑连接"""
        current_item = self.conn_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, "警告", "请选择要编辑的连接")
            return
        
        data = current_item.data(0, Qt.UserRole)
        if not data or data.get('type') != 'connection':
            QMessageBox.warning(self, "警告", "请选择一个连接")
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
                    self.status_bar.showMessage("连接配置已更新，请重新连接")
            else:
                QMessageBox.critical(self, "错误", "保存连接失败")

    def delete_connection(self):
        """删除连接"""
        current_item = self.conn_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, "警告", "请选择要删除的连接")
            return
        
        data = current_item.data(0, Qt.UserRole)
        if not data or data.get('type') != 'connection':
            QMessageBox.warning(self, "警告", "请选择一个连接")
            return
        
        name = data['name']
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除连接 '{name}' 吗？",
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
                self.status_bar.showMessage(f"连接 '{name}' 已删除")
            else:
                QMessageBox.critical(self, "错误", "删除连接失败")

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

    def on_tree_item_clicked(self, item, column):
        """单击树节点 - 展开时加载数据库对象或列"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        
        # 如果是连接节点且被展开，加载数据库对象
        if data.get('type') == 'connection' and item.isExpanded():
            # 检查是否已加载（没有占位符）
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'placeholder':
                    self.load_database_objects(item, data['name'])
        
        # 如果是表节点且被展开，加载列
        elif data.get('type') == 'table' and item.isExpanded():
            if item.childCount() > 0:
                first_child_data = item.child(0).data(0, Qt.UserRole)
                if first_child_data and first_child_data.get('type') == 'column_placeholder':
                    self.load_table_columns(item, data['name'])
    
    def on_tree_item_double_clicked(self, item, column):
        """双击树节点 - 连接数据库、加载数据库对象或插入对象名"""
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        
        if data.get('type') == 'connection':
            # 双击连接节点 - 连接到数据库并自动展开
            self.connect_to_database(item)
            # 连接成功后自动展开
            item.setExpanded(True)
        elif data.get('type') == 'database':
            # 双击数据库节点 - 加载该数据库的表和视图
            self.load_database_objects_for_db(item, data)
        elif data.get('type') in ['table', 'view']:
            # 双击表或视图 - 生成 SELECT 查询（支持跨库格式）
            table_name = data.get('name', '')
            if table_name:
                # 获取父节点信息以构建完整的表路径
                parent = item.parent()
                full_table_name = table_name
                conn_name = None
                db_name = None
                
                # 首先检查是否是 DuckDB 连接（通过活动连接判断）
                is_duckdb = False
                temp_parent = parent
                temp_conn_name = None
                
                # 向上查找连接节点
                while temp_parent:
                    temp_data = temp_parent.data(0, Qt.UserRole)
                    if temp_data and temp_data.get('type') == 'connection':
                        temp_conn_name = temp_data.get('name', '')
                        break
                    temp_parent = temp_parent.parent()
                
                # 检查活动连接器的类型
                if temp_conn_name and temp_conn_name in self.active_connectors:
                    connector = self.active_connectors[temp_conn_name]
                    if hasattr(connector, 'get_database_type'):
                        is_duckdb = connector.get_database_type() == 'DuckDB'
                
                # DuckDB 的表/视图直接使用表名，不需要三段式引用
                if is_duckdb:
                    escaped_table = self.escape_identifier(table_name)
                    query = f"SELECT * FROM {escaped_table} LIMIT 100;"
                    current_tab = self.query_tabs.currentWidget()
                    if current_tab and hasattr(current_tab, 'sql_editor'):
                        current_tab.sql_editor.setPlainText(query)
                        current_tab.sql_editor.setFocus()
                    return
                
                # 普通表名（非DuckDB），始终构建完整的三段式引用：连接名.数据库名.表名
                if parent:
                    parent_data = parent.data(0, Qt.UserRole)
                    
                    # 情况1：父节点是数据库节点（在数据库列表下的表）
                    if parent_data and parent_data.get('type') == 'database':
                        db_name = parent_data.get('name', '')
                        # 再往上找连接节点
                        conn_parent = parent.parent()
                        if conn_parent:
                            conn_data = conn_parent.data(0, Qt.UserRole)
                            if conn_data and conn_data.get('type') == 'connection':
                                conn_name = conn_data.get('name', '')
                    
                    # 情况2：父节点是 "表" 分类节点
                    elif parent_data and parent_data.get('type') == 'category' and parent_data.get('category') == 'tables':
                        # 往上找数据库节点
                        db_parent = parent.parent()
                        if db_parent:
                            db_data = db_parent.data(0, Qt.UserRole)
                            if db_data and db_data.get('type') == 'database':
                                db_name = db_data.get('name', '')
                                # 再往上找连接节点
                                conn_parent = db_parent.parent()
                                if conn_parent:
                                    conn_data = conn_parent.data(0, Qt.UserRole)
                                    if conn_data and conn_data.get('type') == 'connection':
                                        conn_name = conn_data.get('name', '')
                    
                    # 情况3：父节点直接是连接节点（直接在连接下的表）
                    elif parent_data and parent_data.get('type') == 'connection':
                        conn_name = parent_data.get('name', '')
                        if conn_name in self.connections:
                            config = self.connections[conn_name]
                            db_name = config.get('database', '')
                
                # 构建完整的三段式引用
                if conn_name and db_name:
                    full_table_name = f"{self.escape_identifier(conn_name)}.{self.escape_identifier(db_name)}.{self.escape_identifier(table_name)}"
                elif conn_name:
                    full_table_name = f"{self.escape_identifier(conn_name)}.{self.escape_identifier(table_name)}"
                else:
                    # 没有找到连接名，直接转义表名
                    full_table_name = self.escape_identifier(table_name)

                query = f"SELECT * FROM {full_table_name} LIMIT 100;"
                # 获取当前活动的查询标签页
                current_tab = self.query_tabs.currentWidget()
                if current_tab and hasattr(current_tab, 'sql_editor'):
                    current_tab.sql_editor.setPlainText(query)
                    current_tab.sql_editor.setFocus()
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
                self.status_bar.showMessage(f"⚠ 连接 '{name}' 已经激活")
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
                            QMessageBox.warning(self, "警告", f"文件加载失败: {msg_load}")
                            success = False
                            message = msg_load
                        else:
                            message = f"已连接到内存数据库并加载文件: {file_name}"
                else:
                    connector = DuckDBConnector(database_path)
                    success, message = connector.connect()
            else:
                QMessageBox.critical(self, "错误", f"不支持的数据库类型: {db_type}")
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
                if db_type in ['MySQL', 'StarRocks']:
                    status_text = f"✓ 已连接: {config['database']} @ {config['host']}:{config['port']}"
                    msg_text = f"已成功连接到 {db_type} 数据库: {config['database']}"
                else:
                    status_text = f"✓ 已连接: {db_type} - {Path(config['database']).name}"
                    msg_text = f"已成功连接到 {db_type} 数据库: {config['database']}"
                
                # 显示所有活动连接
                active_count = len(self.active_connectors)
                if active_count > 1:
                    # 显示所有活动连接的名称
                    conn_names = ', '.join(self.active_connectors.keys())
                    status_text = f"✓ 已连接 {active_count} 个数据库: {conn_names}"
                
                self.connection_status.setText(status_text)
                self.connection_status.setStyleSheet(
                    "QLabel { background-color: #d4edda; color: #155724; padding: 5px; border-radius: 3px; font-weight: bold; }"
                )
                self.status_bar.showMessage(f"✓ 已连接到: {name}")
                # 移除弹框提示，状态栏已经显示了连接信息
                # QMessageBox.information(self, "连接成功", msg_text)
            else:
                QMessageBox.critical(self, "连接失败", message)
                self.current_connector = None
                self.connection_status.setText("⚠ 未连接数据库")
                self.connection_status.setStyleSheet(
                    "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
                )

        except Exception as e:
            QMessageBox.critical(self, "错误", f"连接出错: {str(e)}")
            self.current_connector = None
            self.connection_status.setText("⚠ 未连接数据库")
            self.connection_status.setStyleSheet(
                "QLabel { background-color: #fff3cd; color: #856404; padding: 5px; border-radius: 3px; }"
            )

    def load_database_objects(self, parent_item, connection_name):
        """加载数据库对象（表、视图等）或数据库列表"""
        parent_item.takeChildren()  # 清除旧的子节点
        
        if connection_name not in self.active_connectors:
            return
        
        self.current_connector = self.active_connectors[connection_name]
        
        try:
            connection = self.current_connector.get_connection()
            cursor = connection.cursor()
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.current_connector, 'get_database_type'):
                db_type = self.current_connector.get_database_type()
            
            # 检查是否指定了数据库
            config = self.connections.get(connection_name, {})
            database = config.get('database', '')
            
            # 如果没有指定数据库（MySQL/StarRocks），显示所有数据库列表
            if not database and db_type in ['MySQL', 'StarRocks']:
                self.load_databases_list(parent_item, cursor, connection_name)
                cursor.close()
                return
            
            # 加载表 - 直接添加到父节点，不使用分类
            tables = []
            if db_type in ['MySQL', 'StarRocks']:
                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()
            elif db_type == 'SQLite':
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
                tables = cursor.fetchall()
            elif db_type == 'DuckDB':
                # DuckDB 查询所有表和视图（包括从CSV/Parquet创建的视图）
                try:
                    # 使用 information_schema 查询所有表和视图
                    cursor.execute("""
                        SELECT table_name 
                        FROM information_schema.tables 
                        WHERE table_schema = 'main'
                        ORDER BY table_name
                    """)
                    tables = cursor.fetchall()
                except:
                    # 如果 information_schema 不可用，使用 SHOW TABLES
                    cursor.execute("SHOW TABLES")
                    tables = cursor.fetchall()
            
            # 添加表节点
            for table in tables:
                table_name = table[0]
                table_item = QTreeWidgetItem(parent_item)
                
                # 直接使用表名显示（DuckDB的视图已经是清晰的名称）
                table_item.setText(0, table_name)
                table_item.setIcon(0, self.icon_table)
                table_item.setData(0, Qt.UserRole, {'type': 'table', 'name': table_name})
                
                # 添加占位符，表示可以展开查看列（但不显示）
                col_placeholder = QTreeWidgetItem(table_item)
                col_placeholder.setHidden(True)  # 隐藏占位符，避免显示空白行
                col_placeholder.setData(0, Qt.UserRole, {'type': 'column_placeholder', 'table': table_name})
            
            cursor.close()
            
            # 如果没有表或视图，显示提示信息
            if len(tables) == 0:
                empty_item = QTreeWidgetItem(parent_item)
                empty_item.setText(0, "📭 暂无表或视图")
                empty_item.setForeground(0, QColor("#999999"))
                self.status_bar.showMessage(f"✓ 数据库为空，请使用'📁 加载文件'导入数据")
            else:
                self.status_bar.showMessage(f"✓ 加载了 {len(tables)} 个表/视图")
            
            # 确保父节点保持展开状态
            parent_item.setExpanded(True)
            
        except Exception as e:
            error_item = QTreeWidgetItem(parent_item)
            error_item.setText(0, f"❌ 加载失败: {str(e)}")
            error_item.setForeground(0, QColor("#d32f2f"))
            self.status_bar.showMessage(f"✗ 加载数据库对象失败: {str(e)}")
    
    def load_table_columns(self, table_item, table_name):
        """加载表的列信息"""
        table_item.takeChildren()  # 清除占位符
        
        if not self.current_connector:
            return
        
        try:
            connection = self.current_connector.get_connection()
            cursor = connection.cursor()
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(self.current_connector, 'get_database_type'):
                db_type = self.current_connector.get_database_type()
            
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
            error_item.setText(0, f"加载列失败: {str(e)}")
    
    def load_databases_list(self, parent_item, cursor, connection_name):
        """加载数据库列表（用于未指定数据库的连接）"""
        try:
            cursor.execute("SHOW DATABASES")
            databases = cursor.fetchall()
            
            # 创建数据库节点
            databases_node = QTreeWidgetItem(parent_item)
            databases_node.setText(0, "数据库列表")
            databases_node.setIcon(0, self.icon_database)
            databases_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'databases'})
            
            # 系统数据库列表
            system_dbs = ['information_schema', 'mysql', 'performance_schema', 'sys']
            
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
                    'connection': connection_name
                })
                
                # 添加占位符，使数据库节点可展开（但不显示）
                placeholder = QTreeWidgetItem(db_item)
                placeholder.setHidden(True)  # 隐藏占位符，避免显示空白行
                placeholder.setData(0, Qt.UserRole, {'type': 'placeholder'})
            
            databases_node.setExpanded(True)
            self.status_bar.showMessage(f"加载了 {len(databases)} 个数据库")
            
            # 确保父节点保持展开状态
            parent_item.setExpanded(True)
            
        except Exception as e:
            error_item = QTreeWidgetItem(parent_item)
            error_item.setText(0, f"加载数据库列表失败: {str(e)}")
    
    def load_database_objects_for_db(self, db_item, db_data):
        """加载特定数据库的对象（表、视图等）"""
        # 检查是否已加载
        if db_item.childCount() > 0:
            first_child = db_item.child(0)
            first_child_data = first_child.data(0, Qt.UserRole)
            if first_child_data and first_child_data.get('type') != 'placeholder':
                # 已加载，保持展开状态
                db_item.setExpanded(True)
                # 展开子节点（表和视图分类）
                for i in range(db_item.childCount()):
                    child = db_item.child(i)
                    child.setExpanded(True)
                return
        
        # 清除占位符
        db_item.takeChildren()
        
        db_name = db_data.get('name')
        connection_name = db_data.get('connection')
        
        if connection_name not in self.active_connectors:
            error_item = QTreeWidgetItem(db_item)
            error_item.setText(0, "连接未激活")
            return
        
        try:
            connector = self.active_connectors[connection_name]
            connection = connector.get_connection()
            cursor = connection.cursor()
            
            # 切换到该数据库
            cursor.execute(f"USE `{db_name}`")
            
            # 获取数据库类型
            db_type = "MySQL"
            if hasattr(connector, 'get_database_type'):
                db_type = connector.get_database_type()
            
            # 加载表
            tables_node = QTreeWidgetItem(db_item)
            tables_node.setText(0, "表")
            tables_node.setIcon(0, self.icon_table)
            tables_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'tables'})
            
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            
            for table in tables:
                table_item = QTreeWidgetItem(tables_node)
                table_item.setText(0, table[0])
                table_item.setIcon(0, self.icon_table)
                table_item.setData(0, Qt.UserRole, {
                    'type': 'table',
                    'name': table[0],
                    'database': db_name,
                    'connection': connection_name
                })
            
            tables_node.setExpanded(True)
            
            # 加载视图
            views_node = QTreeWidgetItem(db_item)
            views_node.setText(0, "视图")
            views_node.setIcon(0, self.icon_view)
            views_node.setData(0, Qt.UserRole, {'type': 'category', 'category': 'views'})
            
            cursor.execute("SHOW FULL TABLES WHERE Table_type = 'VIEW'")
            views = cursor.fetchall()
            
            for view in views:
                view_item = QTreeWidgetItem(views_node)
                view_item.setText(0, view[0])
                view_item.setIcon(0, self.icon_view)
                view_item.setData(0, Qt.UserRole, {
                    'type': 'view',
                    'name': view[0],
                    'database': db_name,
                    'connection': connection_name
                })
            
            if views:
                views_node.setExpanded(True)
            
            cursor.close()
            
            # 展开数据库节点和子分类节点
            db_item.setExpanded(True)
            tables_node.setExpanded(True)
            if views:
                views_node.setExpanded(True)
            
            self.status_bar.showMessage(f"✓ 加载了数据库 '{db_name}': {len(tables)} 个表, {len(views)} 个视图")
            
        except Exception as e:
            error_item = QTreeWidgetItem(db_item)
            error_item.setText(0, f"加载失败: {str(e)}")
            self.status_bar.showMessage(f"✗ 加载数据库对象失败: {str(e)}")
    
    def show_context_menu(self, pos):
        """显示右键菜单"""
        item = self.conn_tree.itemAt(pos)
        if not item:
            return
        
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        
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
            refresh_action = QAction("刷新", self)
            refresh_action.triggered.connect(lambda: self.refresh_database_objects(item, name))
            menu.addAction(refresh_action)
            
            disconnect_action = QAction("断开连接", self)
            disconnect_action.triggered.connect(lambda: self.disconnect_database(name))
            menu.addAction(disconnect_action)
            
            menu.addSeparator()
        else:
            # 未连接，显示连接选项
            connect_action = QAction("连接", self)
            connect_action.triggered.connect(lambda: self.connect_to_database(item))
            menu.addAction(connect_action)
            
            menu.addSeparator()

        edit_action = QAction("编辑", self)
        edit_action.triggered.connect(self.edit_connection)
        menu.addAction(edit_action)

        delete_action = QAction("删除", self)
        delete_action.triggered.connect(self.delete_connection)
        menu.addAction(delete_action)

        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def show_database_context_menu(self, pos, item, data):
        """显示数据库节点的右键菜单"""
        db_name = data.get('name')
        connection_name = data.get('connection')

        menu = QMenu()

        # 使用此数据库
        use_action = QAction(f"使用数据库 '{db_name}'", self)
        use_action.triggered.connect(lambda: self.use_database(connection_name, db_name))
        menu.addAction(use_action)

        menu.addSeparator()

        # 查看数据库信息
        info_action = QAction("查看数据库信息", self)
        info_action.triggered.connect(lambda: self.show_database_info(db_name))
        menu.addAction(info_action)

        menu.addSeparator()

        # 导出数据库结构
        export_schema_action = QAction("导出数据库结构", self)
        export_schema_action.triggered.connect(lambda: self.export_database_schema(connection_name, db_name))
        menu.addAction(export_schema_action)

        # 导出数据库结构和数据
        export_all_action = QAction("导出数据库结构和数据", self)
        export_all_action.triggered.connect(lambda: self.export_database_schema_and_data(connection_name, db_name))
        menu.addAction(export_all_action)

        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def use_database(self, connection_name, db_name):
        """切换到指定的数据库"""
        if connection_name not in self.active_connectors:
            QMessageBox.warning(self, "警告", f"连接 '{connection_name}' 未激活")
            return
        
        try:
            connector = self.active_connectors[connection_name]
            connection = connector.get_connection()
            cursor = connection.cursor()
            
            # 切换数据库
            cursor.execute(f"USE `{db_name}`")
            cursor.close()
            
            # 更新配置中的数据库名
            if connection_name in self.connections:
                self.connections[connection_name]['database'] = db_name
                # 保存到配置
                self.config_manager.save_connection(
                    self.connections[connection_name]['name'],
                    self.connections[connection_name]
                )
            
            # 重新加载数据库对象
            root = self.conn_tree.invisibleRootItem()
            for i in range(root.childCount()):
                child = root.child(i)
                child_data = child.data(0, Qt.UserRole)
                if child_data and child_data.get('name') == connection_name:
                    self.load_database_objects(child, connection_name)
                    break
            
            self.status_bar.showMessage(f"✓ 已切换到数据库: {db_name}")
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"切换数据库失败: {str(e)}")
    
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
            QMessageBox.warning(self, "警告", f"连接 '{connection_name}' 未激活")
            return

        # 选择保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{db_name}_schema_{timestamp}.sql"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出数据库结构",
            default_filename,
            "SQL 文件 (*.sql);;所有文件 (*)"
        )

        if not file_path:
            return

        try:
            connector = self.active_connectors[connection_name]
            exporter = DatabaseExporter(connector)

            # 显示进度提示
            self.status_bar.showMessage(f"正在导出数据库结构: {db_name}...")
            QApplication.processEvents()

            # 导出结构
            sql_content = exporter.export_schema(db_name, include_drop=True)

            # 保存到文件
            if exporter.save_to_file(sql_content, file_path):
                QMessageBox.information(
                    self,
                    "导出成功",
                    f"数据库结构已成功导出到:\n{file_path}"
                )
                self.status_bar.showMessage(f"✓ 数据库结构导出成功: {file_path}")
            else:
                QMessageBox.critical(self, "错误", "保存文件失败")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出数据库结构失败:\n{str(e)}")
            self.status_bar.showMessage(f"✗ 导出失败: {str(e)}")

    def export_database_schema_and_data(self, connection_name: str, db_name: str):
        """导出数据库结构和数据（DDL + DML）"""
        if connection_name not in self.active_connectors:
            QMessageBox.warning(self, "警告", f"连接 '{connection_name}' 未激活")
            return

        # 确认操作
        reply = QMessageBox.question(
            self,
            "确认导出",
            f"确定要导出数据库 '{db_name}' 的结构和数据吗？\n\n"
            f"注意：如果数据库包含大量数据，这可能需要较长时间。",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # 选择保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{db_name}_full_{timestamp}.sql"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出数据库结构和数据",
            default_filename,
            "SQL 文件 (*.sql);;所有文件 (*)"
        )

        if not file_path:
            return

        try:
            connector = self.active_connectors[connection_name]
            exporter = DatabaseExporter(connector)

            # 显示进度提示
            self.status_bar.showMessage(f"正在导出数据库结构和数据: {db_name}...")
            QApplication.processEvents()

            # 导出结构和数据
            sql_content = exporter.export_schema_and_data(db_name, batch_size=500)

            # 保存到文件
            if exporter.save_to_file(sql_content, file_path):
                QMessageBox.information(
                    self,
                    "导出成功",
                    f"数据库结构和数据已成功导出到:\n{file_path}"
                )
                self.status_bar.showMessage(f"✓ 数据库结构和数据导出成功: {file_path}")
            else:
                QMessageBox.critical(self, "错误", "保存文件失败")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出数据库结构和数据失败:\n{str(e)}")
            self.status_bar.showMessage(f"✗ 导出失败: {str(e)}")

    def show_table_context_menu(self, pos, item, data):
        """显示表/视图的右键菜单"""
        table_name = data.get('name')
        item_type = data.get('type')
        
        menu = QMenu()
        
        # 查询数据
        query_action = QAction("查询数据 (前100行)", self)
        query_action.triggered.connect(lambda: self.query_table_data(table_name))
        menu.addAction(query_action)
        
        # 查询全部
        query_all_action = QAction("查询全部数据", self)
        query_all_action.triggered.connect(lambda: self.query_table_all(table_name))
        menu.addAction(query_all_action)
        
        menu.addSeparator()
        
        # 查看表结构
        desc_action = QAction("查看表结构", self)
        desc_action.triggered.connect(lambda: self.describe_table(table_name))
        menu.addAction(desc_action)
        
        menu.addSeparator()
        
        # 导出数据
        export_action = QAction("导出数据...", self)
        export_action.triggered.connect(lambda: self.export_table_data(table_name))
        menu.addAction(export_action)
        
        menu.addSeparator()
        
        # 复制表名
        copy_action = QAction("复制表名", self)
        copy_action.triggered.connect(lambda: self.copy_table_name(table_name))
        menu.addAction(copy_action)
        
        # 生成 SQL
        gen_select_action = QAction("生成 SELECT 语句", self)
        gen_select_action.triggered.connect(lambda: self.generate_select_sql(table_name))
        menu.addAction(gen_select_action)
        
        if item_type == 'table':
            menu.addSeparator()
            
            # 清空表
            truncate_action = QAction("清空表数据", self)
            truncate_action.triggered.connect(lambda: self.truncate_table(table_name))
            menu.addAction(truncate_action)
            
            # 删除表
            drop_action = QAction("删除表", self)
            drop_action.triggered.connect(lambda: self.drop_table(table_name))
            menu.addAction(drop_action)
        
        menu.exec_(self.conn_tree.mapToGlobal(pos))
    
    def refresh_database_objects(self, item, name):
        """刷新数据库对象列表"""
        if name not in self.active_connectors:
            QMessageBox.warning(self, "警告", f"连接 '{name}' 未激活")
            return
        
        # 重新加载数据库对象
        self.load_database_objects(item, name)
        self.status_bar.showMessage(f"✓ 已刷新连接 '{name}' 的数据库对象")
    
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
                self.status_bar.showMessage(f"✓ 已自动刷新连接 '{connection_name}' 的表列表")
                break
    
    def disconnect_database(self, name):
        """断开数据库连接"""
        if name not in self.active_connectors:
            return
        
        reply = QMessageBox.question(
            self, "确认断开", 
            f"确定要断开连接 '{name}' 吗？",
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
                    placeholder.setText(0, "加载中...")
                    break
            
            # 如果是当前连接，清除
            if self.current_connector == connector:
                self.current_connector = None
            
            self.status_bar.showMessage(f"✓ 已断开连接 '{name}'")
    
    # ==================== 表操作方法 ====================
    
    def query_table_data(self, table_name):
        """查询表数据（前100行）"""
        escaped_table = self.escape_identifier(table_name)
        sql = f"SELECT * FROM {escaped_table} LIMIT 100"
        self.sql_editor.setPlainText(sql)
        self.execute_queries()

    def query_table_all(self, table_name):
        """查询表全部数据"""
        reply = QMessageBox.question(
            self, "确认查询",
            f"确定要查询表 '{table_name}' 的全部数据吗？\n数据量大时可能需要较长时间。",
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
            QMessageBox.warning(self, "警告", "请先连接数据库")
            return

        # 根据数据库类型使用不同的查询
        db_type = "MySQL"
        if hasattr(self.current_connector, 'get_database_type'):
            db_type = self.current_connector.get_database_type()

        escaped_table = self.escape_identifier(table_name)
        if db_type in ['MySQL', 'StarRocks']:
            sql = f"DESC {escaped_table}"
        elif db_type == 'SQLite':
            sql = f"PRAGMA table_info({escaped_table})"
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
            QMessageBox.warning(self, "警告", "请先连接数据库")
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
                self.status_bar.showMessage("⚠ 表中没有数据")
                return
            
            # 选择导出格式
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出数据",
                f"{table_name}.sql",
                "SQL 文件 (*.sql);;CSV 文件 (*.csv);;所有文件 (*.*)"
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
                    generator = InsertSQLGenerator(table_name, columns, rows)
                    sql_content = generator.generate()
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(sql_content)
                
                self.status_bar.showMessage(f"✓ 数据已导出到: {file_path}")
        
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败: {str(e)}")
    
    def copy_table_name(self, table_name):
        """复制表名到剪贴板"""
        from PyQt5.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        clipboard.setText(table_name)
        self.status_bar.showMessage(f"✓ 已复制表名: {table_name}")

    def generate_select_sql(self, table_name):
        """生成 SELECT 语句"""
        escaped_table = self.escape_identifier(table_name)
        sql = f"SELECT * FROM {escaped_table} LIMIT 100;"
        self.sql_editor.setPlainText(sql)
        self.status_bar.showMessage(f"✓ 已生成 SELECT 语句")

    def truncate_table(self, table_name):
        """清空表数据"""
        reply = QMessageBox.question(
            self, "确认清空",
            f"确定要清空表 '{table_name}' 的所有数据吗？\n此操作不可恢复！",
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
            self, "确认删除",
            f"确定要删除表 '{table_name}' 吗？\n此操作不可恢复！",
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
            self.status_bar.showMessage(f"加载连接配置失败: {str(e)}")
    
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
        about_text = """
        <h2>DataMaster - 专业 SQL 编辑器</h2>
        <p><b>版本:</b> 1.0.0</p>
        <p><b>功能特点:</b></p>
        <ul>
            <li>✅ 支持 MySQL、StarRocks、SQLite、DuckDB</li>
            <li>✅ 跨库查询和数据传输</li>
            <li>✅ SQL 语法高亮和行号显示</li>
            <li>✅ 常用 SQL 片段管理</li>
            <li>✅ 查询历史和任务保存</li>
            <li>✅ AI 辅助 SQL 生成</li>
            <li>✅ 多结果集展示和导出</li>
        </ul>
        <p><b>快捷键:</b></p>
        <ul>
            <li>F5 - 执行查询</li>
            <li>Ctrl+N - 新建连接</li>
            <li>Ctrl+S - 保存任务</li>
            <li>Ctrl+Q - 退出</li>
        </ul>
        """
        QMessageBox.about(self, "关于 DataMaster", about_text)
    
    def open_ai_config(self):
        """打开 AI 配置对话框"""
        dialog = AIConfigDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            # 重新初始化 AI 生成器
            self.init_ai_generator()
            if self.ai_generator:
                self.status_bar.showMessage("✓ AI 配置已保存")
    
    def open_cross_db_transfer(self):
        """打开跨库传输对话框"""
        if len(self.connections) < 2:
            QMessageBox.warning(self, "警告", "至少需要配置 2 个数据库连接才能使用跨库传输功能")
            return
        
        if len(self.active_connectors) < 2:
            QMessageBox.information(
                self, "提示", 
                "跨库传输需要同时连接至少 2 个数据库。\n\n"
                "请先连接源数据库和目标数据库，然后再使用此功能。\n\n"
                "提示：双击左侧的连接名称即可连接数据库，可以同时连接多个数据库。"
            )
            return
        
        dialog = CrossDBTransferDialog(self, self.connections, self.active_connectors)
        dialog.exec_()
    
    def generate_sql_from_ai(self):
        """使用 AI 生成 SQL"""
        prompt = self.ai_input.toPlainText().strip()
        if not prompt:
            QMessageBox.warning(self, "警告", "请输入查询描述")
            return
        
        if not self.ai_generator:
            reply = QMessageBox.question(
                self, "AI 未配置", 
                "AI 功能尚未配置，是否现在配置？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.open_ai_config()
            return
        
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, "警告", "请先连接到数据库")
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
            
            self.status_bar.showMessage("正在生成 SQL...")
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
                
                self.status_bar.showMessage("✨ SQL 生成成功")
                self.ai_input.clear()
            else:
                self.add_to_ai_history(f"❌ 错误: {result}", "error")
                QMessageBox.critical(self, "错误", result)
                self.status_bar.showMessage("生成 SQL 失败")
        
        except Exception as e:
            self.add_to_ai_history(f"❌ 错误: {str(e)}", "error")
            QMessageBox.critical(self, "错误", f"生成 SQL 失败: {str(e)}")
            self.status_bar.showMessage("生成 SQL 失败")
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
            color = "#7c3aed"
        else:  # error
            color = "#dc2626"
        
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
            QMessageBox.warning(self, "警告", "请先连接数据库")
            return
        
        # 使用文件导入对话框（支持 CSV、JSON、Excel）
        dialog = FileImportDialog(self, self.current_connector)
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
                        self.status_bar.showMessage(f"✓ 文件导入成功，已刷新表列表")
                        break
    
    def copy_to_clipboard(self, text: str):
        """复制文本到剪贴板"""
        from PyQt5.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        self.status_bar.showMessage("✓ 已复制到剪贴板")
    
    def get_schema_info(self) -> dict:
        """获取数据库架构信息"""
        schema_info = {}
        
        if not self.current_connector or not self.current_connector.is_connected():
            return schema_info
        
        try:
            connection = self.current_connector.get_connection()
            cursor = connection.cursor()
            
            # 获取所有表
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            
            # 对每个表获取列信息
            for table in tables:
                table_name = table[0]
                cursor.execute(f"DESCRIBE {table_name}")
                columns = cursor.fetchall()
                schema_info[table_name] = [col[0] for col in columns]
            
            cursor.close()
        except Exception as e:
            # 如果获取失败，返回空架构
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
            QMessageBox.warning(self, "警告", "请输入或选中 SQL 查询")
            return

        # 检查是否是跨库查询
        cross_db_executor = CrossDBSQLExecutor(self.active_connectors, self.current_connector)
        is_cross_db = cross_db_executor.is_cross_db_query(sql_text)
        
        if is_cross_db:
            # 显示跨库查询信息
            info = cross_db_executor.get_cross_db_info(sql_text)
            self.status_bar.showMessage(info.replace('\n', ' | '))
            
            # 执行跨库查询
            self.progress_bar.setVisible(True)
            
            start_time = time.time()
            success, result, error = cross_db_executor.execute_cross_db_query(sql_text)
            execution_time_ms = int((time.time() - start_time) * 1000)
            
            self.progress_bar.setVisible(False)
            
            # 记录查询日志
            connection_name = "跨库查询"
            row_count = 0
            
            if success:
                if isinstance(result, tuple) and len(result) == 2:
                    # SELECT 查询结果
                    columns, rows = result
                    row_count = len(rows)
                    self.display_cross_db_result(sql_text, columns, rows)
                    self.status_bar.showMessage(f"✓ 跨库查询成功，返回 {row_count} 行")
                    
                    # 记录成功日志
                    self.config_manager.add_query_history(
                        connection_name, sql_text, execution_time_ms, row_count, 'success', None
                    )
                else:
                    # INSERT 等操作结果
                    row_count = result if isinstance(result, int) else 0
                    # 成功信息已在状态栏显示，不需要弹框
                    self.status_bar.showMessage(f"✓ 跨库操作成功: {error}")
                    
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
                self.status_bar.showMessage(f"✗ 跨库查询失败")
                
                # 在结果区域显示错误信息
                self.result_tabs.clear()
                error_tab = QWidget()
                error_layout = QVBoxLayout(error_tab)
                
                # 标题和复制按钮
                header_layout = QHBoxLayout()
                error_label = QLabel("❌ 跨库查询失败")
                error_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #d32f2f; padding: 10px;")
                header_layout.addWidget(error_label)
                header_layout.addStretch()
                
                # 复制按钮
                copy_btn = QPushButton("📋 复制错误信息")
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
                error_msg = f"错误信息:\n{error}\n\nSQL:\n{sql_text}"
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
                
                self.result_tabs.addTab(error_tab, "❌ 错误")
                
                # 记录失败日志
                self.config_manager.add_query_history(
                    connection_name, sql_text, execution_time_ms, 0, 'error', error
                )
            
            return
        
        # 普通查询（非跨库）
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, "警告", "请先连接数据库")
            return

        # 解析多条 SQL（按分号分隔）
        sql_list = self.parse_sql_statements(sql_text)

        if not sql_list:
            QMessageBox.warning(self, "警告", "没有有效的 SQL 查询")
            return

        # 开始执行
        self.progress_bar.setVisible(True)
        self.status_bar.showMessage(f"正在执行 {len(sql_list)} 条查询...")

        # 创建工作线程
        self.worker = QueryWorker(self.current_connector, sql_list)
        self.worker.progress.connect(self.status_bar.showMessage)
        self.worker.result_ready.connect(self.on_query_result)
        self.worker.finished.connect(self.on_query_finished)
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
        tab = ResultTab(sql, columns, rows, "跨库查询")
        self.result_tabs.addTab(tab, "🔄 跨库查询结果")
        
        self.export_all_action.setEnabled(True)
    
    def on_query_result(self, results, combined_sql, error, total_time_ms):
        """查询结果回调"""
        self.progress_bar.setVisible(False)

        # 获取当前连接名称
        connection_name = "未知"
        for name, connector in self.active_connectors.items():
            if connector == self.current_connector:
                connection_name = name
                break

        if error:
            # 不使用弹窗，改为在状态栏和结果区域显示错误
            self.status_bar.showMessage(f"✗ 查询失败")
            
            # 在结果区域显示错误信息
            self.result_tabs.clear()
            error_tab = QWidget()
            error_layout = QVBoxLayout(error_tab)
            
            # 标题和复制按钮
            header_layout = QHBoxLayout()
            error_label = QLabel("❌ SQL 执行失败")
            error_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #d32f2f; padding: 10px;")
            header_layout.addWidget(error_label)
            header_layout.addStretch()
            
            # 复制按钮
            copy_btn = QPushButton("📋 复制错误信息")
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
            
            self.result_tabs.addTab(error_tab, "❌ 错误")
            
            # 记录失败日志
            self.config_manager.add_query_history(
                connection_name, combined_sql, total_time_ms, 0, 'error', error
            )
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
            tab = ResultTab(sql, columns, rows, table_name)
            tab_name = f"查询 {idx + 1} ({table_name})"
            self.result_tabs.addTab(tab, tab_name)
            total_rows += row_count
            
            # 记录每条查询的成功日志
            self.config_manager.add_query_history(
                connection_name, sql, exec_time_ms, row_count, 'success', None
            )

        # 只要有结果集就启用导出按钮（即使返回0行）
        if len(results) > 0:
            self.export_all_action.setEnabled(True)
        
        self.status_bar.showMessage(f"✓ 查询完成，共 {len(results)} 个结果集，{total_rows} 行，耗时 {total_time_ms}ms")
        
        # 如果执行了 DDL 操作，自动刷新当前连接的表列表
        if has_ddl and connection_name != "未知":
            self.auto_refresh_after_ddl(connection_name)

    def on_query_finished(self):
        """查询完成"""
        self.progress_bar.setVisible(False)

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
            QMessageBox.warning(self, "警告", "SQL 编辑器内容为空，无法保存任务")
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
                self.status_bar.showMessage(f"✓ SQL 任务已保存: {task_data['task_name']}")
                self.status_bar.showMessage(f"✓ 任务 '{task_data['task_name']}' 已保存")
            else:
                QMessageBox.critical(self, "错误", "保存 SQL 任务失败")
    
    def load_sql_task(self, task_name: str):
        """加载 SQL 任务到编辑器"""
        task = self.config_manager.get_sql_task(task_name)
        if task:
            self.sql_editor.setPlainText(task['sql_content'])
            self.status_bar.showMessage(f"✓ 已加载任务: {task_name}")
        else:
            QMessageBox.warning(self, "警告", f"未找到任务: {task_name}")
    
    # ==================== 常用片段管理 ====================
    
    def insert_snippet(self):
        """插入选中的常用片段到 SQL 编辑器"""
        snippet_content = self.snippet_combo.currentData()
        
        if not snippet_content:
            self.status_bar.showMessage("⚠ 请先选择一个常用片段")
            return
        
        # 获取当前光标位置
        cursor = self.sql_editor.textCursor()
        
        # 插入片段内容
        cursor.insertText(snippet_content)
        
        # 重置下拉框选择
        self.snippet_combo.setCurrentIndex(0)
        
        self.status_bar.showMessage("✓ 已插入片段")
    
    def open_file_import(self):
        """打开文件导入对话框"""
        if not self.current_connector or not self.current_connector.is_connected():
            QMessageBox.warning(self, "警告", "请先连接数据库")
            return
        
        dialog = FileImportDialog(self, self.current_connector)
        if dialog.exec_() == QDialog.Accepted:
            # 刷新数据库对象树
            self.refresh_database_objects()
            self.status_bar.showMessage("✓ 文件导入完成")
    
    def manage_snippets(self):
        """管理常用片段"""
        dialog = ManageSnippetsDialog(self, self.config_manager)
        if dialog.exec_() == QDialog.Accepted:
            # 重新加载片段列表
            self.load_snippets()
            self.status_bar.showMessage("✓ 片段列表已更新")
    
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
        tab_name = f"查询 {tab_count + 1}"
        
        query_tab = QueryTab(tab_name, self)
        query_tab.execute_requested.connect(self.execute_query_from_tab)
        query_tab.set_result_tabs(self.result_tabs)
        
        # 加载片段列表
        snippets = self.config_manager.get_all_snippets()
        query_tab.load_snippets(snippets)
        
        # 更新连接状态
        if self.current_connector and self.current_connector.is_connected():
            conn_name = getattr(self.current_connector, 'connection_name', '未知')
            query_tab.update_connection_status(f"✓ 已连接: {conn_name}")
        
        index = self.query_tabs.addTab(query_tab, tab_name)
        self.query_tabs.setCurrentIndex(index)
        
        # 更新 sql_editor 引用以保持兼容性
        self.sql_editor = query_tab.sql_editor
        
        return query_tab
    
    def close_query_tab(self, index):
        """关闭查询标签页"""
        if self.query_tabs.count() <= 1:
            QMessageBox.warning(self, "警告", "至少需要保留一个查询窗口")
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
    
    def show_query_tab_context_menu(self, pos):
        """显示查询标签页右键菜单"""
        tab_bar = self.query_tabs.tabBar()
        index = tab_bar.tabAt(pos)
        
        if index < 0:
            return
        
        menu = QMenu(self)
        
        rename_action = QAction("重命名", self)
        rename_action.triggered.connect(lambda: self.rename_query_tab(index))
        menu.addAction(rename_action)
        
        menu.addSeparator()
        
        close_action = QAction("关闭", self)
        close_action.triggered.connect(lambda: self.close_query_tab(index))
        menu.addAction(close_action)
        
        close_others_action = QAction("关闭其他", self)
        close_others_action.triggered.connect(lambda: self.close_other_query_tabs(index))
        menu.addAction(close_others_action)
        
        close_all_action = QAction("关闭所有", self)
        close_all_action.triggered.connect(self.close_all_query_tabs)
        menu.addAction(close_all_action)
        
        menu.exec_(tab_bar.mapToGlobal(pos))
    
    def rename_query_tab(self, index):
        """重命名查询标签页"""
        old_name = self.query_tabs.tabText(index)
        new_name, ok = QInputDialog.getText(
            self, "重命名查询窗口", "输入新名称:", 
            QLineEdit.Normal, old_name
        )
        
        if ok and new_name:
            self.query_tabs.setTabText(index, new_name)
    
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
            self, "确认", "确定要关闭所有查询窗口吗？",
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
        self.status_bar.showMessage("✓ 已插入片段")
    
    def save_sql_task_from_tab(self, query_tab):
        """从标签页保存 SQL 任务"""
        sql_text = query_tab.get_sql_text().strip()
        if not sql_text:
            QMessageBox.warning(self, "警告", "SQL 内容为空")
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
                # 状态栏消息已经显示
                self.status_bar.showMessage(f"✓ 已保存任务: {task_data['task_name']}")
            else:
                QMessageBox.warning(self, "失败", "保存 SQL 任务失败")
    
    # ==================== 批量导出 ====================

    def export_all_results(self):
        """导出所有结果集"""
        if self.result_tabs.count() == 0:
            QMessageBox.warning(self, "警告", "没有可导出的结果")
            return

        # 选择输出目录
        dir_path = QFileDialog.getExistingDirectory(self, "选择输出目录")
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

            self.status_bar.showMessage(f"✓ 导出完成: {export_count} 个结果集到 {dir_path}")
            self.status_bar.showMessage(f"已导出 {export_count} 个结果集")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败: {str(e)}")

    # ==================== 键盘快捷键 ====================

    def keyPressEvent(self, event):
        """处理键盘事件"""
        if event.key() == Qt.Key_F5:
            if self.execute_btn.isEnabled():
                self.execute_queries()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        """窗口关闭事件"""
        if self.current_connector:
            self.current_connector.disconnect()
        event.accept()


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 应用自定义现代化浅色主题
    app.setStyleSheet("""
        /* 全局样式 */
        QWidget {
            background-color: #ffffff;
            color: #2c3e50;
            font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            font-size: 13px;
        }
        
        /* 主窗口 */
        QMainWindow {
            background-color: #f5f6fa;
        }
        
        /* 菜单栏 */
        QMenuBar {
            background-color: #ffffff;
            color: #2c3e50;
            border-bottom: 1px solid #e1e4e8;
            padding: 4px;
        }
        QMenuBar::item {
            background-color: transparent;
            padding: 6px 12px;
            border-radius: 4px;
        }
        QMenuBar::item:selected {
            background-color: #f0f0f0;
        }
        QMenuBar::item:pressed {
            background-color: #e0e0e0;
        }
        
        /* 菜单 */
        QMenu {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #e1e4e8;
            border-radius: 6px;
            padding: 4px;
        }
        QMenu::item {
            padding: 8px 24px;
            border-radius: 4px;
        }
        QMenu::item:selected {
            background-color: #0078d4;
            color: white;
        }
        
        /* 工具栏 */
        QToolBar {
            background-color: #ffffff;
            border: none;
            spacing: 4px;
            padding: 4px;
        }
        QToolButton {
            background-color: transparent;
            color: #2c3e50;
            border: none;
            border-radius: 4px;
            padding: 8px 12px;
        }
        QToolButton:hover {
            background-color: #f0f0f0;
        }
        QToolButton:pressed {
            background-color: #0078d4;
            color: white;
        }
        
        /* 按钮 */
        QPushButton {
            background-color: #e8e8e8;
            color: #2c3e50;
            border: 1px solid #d1d5db;
            border-radius: 4px;
            padding: 8px 16px;
            font-weight: normal;
        }
        QPushButton:hover {
            background-color: #d8d8d8;
            border-color: #b0b0b0;
        }
        QPushButton:pressed {
            background-color: #c8c8c8;
        }
        QPushButton:disabled {
            background-color: #f0f0f0;
            color: #999999;
        }
        
        /* 输入框 */
        QLineEdit, QTextEdit, QPlainTextEdit {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #d1d5db;
            border-radius: 4px;
            padding: 6px 8px;
            selection-background-color: #0078d4;
            selection-color: white;
        }
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
            border: 1px solid #0078d4;
        }
        
        /* 下拉框 */
        QComboBox {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #d1d5db;
            border-radius: 4px;
            padding: 6px 8px;
        }
        QComboBox:hover {
            border: 1px solid #0078d4;
        }
        QComboBox::drop-down {
            border: none;
            width: 20px;
        }
        QComboBox QAbstractItemView {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #e1e4e8;
            selection-background-color: #0078d4;
            selection-color: white;
        }
        
        /* 树形控件 */
        QTreeWidget {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #e1e4e8;
            border-radius: 4px;
            outline: 0;
            show-decoration-selected: 0;
        }
        QTreeWidget::item {
            padding: 8px;
            border-radius: 4px;
            margin: 1px 2px;
            outline: 0;
            border: 0;
        }
        QTreeWidget::item:hover {
            background-color: #f0f0f0;
        }
        QTreeWidget::item:selected {
            background-color: transparent;
            color: #2c3e50;
            border: 0;
            outline: 0;
        }
        QTreeWidget::item:selected:active {
            background-color: transparent;
            outline: 0;
            border: 0;
        }
        QTreeWidget::item:selected:!active {
            background-color: transparent;
            outline: 0;
            border: 0;
        }
        QTreeWidget::item:focus {
            background-color: transparent;
            outline: 0;
            border: 0;
        }
        QTreeWidget:focus {
            outline: 0;
            border: 1px solid #e1e4e8;
        }
        QTreeWidget::branch {
            background: transparent;
        }
        QTreeWidget::branch:has-children:!has-siblings:closed,
        QTreeWidget::branch:closed:has-children:has-siblings {
            border-image: none;
            image: none;
        }
        QTreeWidget::branch:open:has-children:!has-siblings,
        QTreeWidget::branch:open:has-children:has-siblings {
            border-image: none;
            image: none;
        }
        
        /* 表格 */
        QTableWidget {
            background-color: #ffffff;
            color: #2c3e50;
            gridline-color: #e1e4e8;
            border: 1px solid #e1e4e8;
            border-radius: 4px;
        }
        QTableWidget::item {
            padding: 4px;
        }
        QTableWidget::item:selected {
            background-color: #d8d8d8;
            color: #2c3e50;
        }
        QHeaderView::section {
            background-color: #f5f6fa;
            color: #2c3e50;
            border: none;
            border-right: 1px solid #e1e4e8;
            border-bottom: 1px solid #e1e4e8;
            padding: 6px;
            font-weight: bold;
        }
        
        /* 标签页 */
        QTabWidget::pane {
            border: 1px solid #e1e4e8;
            border-radius: 4px;
            background-color: #ffffff;
        }
        QTabBar::tab {
            background-color: #f5f6fa;
            color: #2c3e50;
            border: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            padding: 8px 16px;
            margin-right: 2px;
        }
        QTabBar::tab:selected {
            background-color: #d8d8d8;
            color: #2c3e50;
        }
        QTabBar::tab:hover {
            background-color: #e8e8e8;
        }
        
        /* 滚动条 */
        QScrollBar:vertical {
            background-color: #f5f6fa;
            width: 12px;
            border-radius: 6px;
        }
        QScrollBar::handle:vertical {
            background-color: #d1d5db;
            border-radius: 6px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #9ca3af;
        }
        QScrollBar:horizontal {
            background-color: #f5f6fa;
            height: 12px;
            border-radius: 6px;
        }
        QScrollBar::handle:horizontal {
            background-color: #d1d5db;
            border-radius: 6px;
            min-width: 20px;
        }
        QScrollBar::handle:horizontal:hover {
            background-color: #9ca3af;
        }
        QScrollBar::add-line, QScrollBar::sub-line {
            border: none;
            background: none;
        }
        
        /* 状态栏 */
        QStatusBar {
            background-color: #ffffff;
            color: #2c3e50;
            border-top: 1px solid #e1e4e8;
        }
        
        /* 分割器 */
        QSplitter::handle {
            background-color: #e1e4e8;
        }
        QSplitter::handle:hover {
            background-color: #0078d4;
        }
        
        /* 对话框 */
        QDialog {
            background-color: #ffffff;
        }
        
        /* 标签 */
        QLabel {
            color: #2c3e50;
        }
        
        /* 复选框 */
        QCheckBox {
            color: #2c3e50;
            spacing: 8px;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border: 2px solid #d1d5db;
            border-radius: 3px;
            background-color: #ffffff;
        }
        QCheckBox::indicator:checked {
            background-color: #0078d4;
            border-color: #0078d4;
        }
        
        /* 进度条 */
        QProgressBar {
            background-color: #f5f6fa;
            border: 1px solid #e1e4e8;
            border-radius: 4px;
            text-align: center;
            color: #2c3e50;
        }
        QProgressBar::chunk {
            background-color: #0078d4;
            border-radius: 3px;
        }
    """)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
