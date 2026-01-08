"""
查询标签页 - 独立的 SQL 查询窗口
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QTabWidget, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from .sql_highlighter import SQLHighlighter


class QueryTab(QWidget):
    """独立的查询标签页"""
    
    # 信号
    execute_requested = pyqtSignal(object, str)  # (query_tab, sql_text)
    
    def __init__(self, tab_name="查询", parent=None):
        super().__init__(parent)
        self.tab_name = tab_name
        self.result_tabs = None  # 结果标签页容器
        self.init_ui()
    
    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 顶部工具栏
        toolbar = QHBoxLayout()
        
        # 常用片段选择
        toolbar.addWidget(QLabel("常用片段:"))
        self.snippet_combo = QComboBox()
        self.snippet_combo.setMinimumWidth(200)
        self.snippet_combo.addItem("-- 选择常用片段 --")
        toolbar.addWidget(self.snippet_combo)
        
        insert_snippet_btn = QPushButton("插入")
        insert_snippet_btn.clicked.connect(self.insert_snippet)
        toolbar.addWidget(insert_snippet_btn)
        
        manage_snippet_btn = QPushButton("管理")
        manage_snippet_btn.clicked.connect(self.manage_snippets)
        toolbar.addWidget(manage_snippet_btn)
        
        toolbar.addStretch()
        
        # 执行按钮
        self.execute_btn = QPushButton("▶ 执行查询 (F5)")
        self.execute_btn.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; font-weight: bold; padding: 8px; }"
            "QPushButton:hover { background-color: #45a049; }"
        )
        self.execute_btn.clicked.connect(self.execute_query)
        toolbar.addWidget(self.execute_btn)
        
        # 保存任务按钮
        save_task_btn = QPushButton("💾 保存任务")
        save_task_btn.clicked.connect(self.save_task)
        toolbar.addWidget(save_task_btn)
        
        layout.addLayout(toolbar)
        
        # SQL 编辑器区域
        sql_label = QLabel("SQL 查询（支持多条，用分号;分隔）:")
        layout.addWidget(sql_label)
        
        # 导入 SQLEditorWithLineNumbers
        from .main_window import SQLEditorWithLineNumbers
        self.sql_editor = SQLEditorWithLineNumbers()
        self.sql_editor.setPlaceholderText(
            "-- 输入 SQL 查询，多条查询用分号分隔\n"
            "-- 提示：可以选中部分 SQL 后按 F5 只执行选中的部分\n"
            "-- 示例:\n"
            "SELECT * FROM user WHERE age > 18;\n"
            "INSERT INTO user (name, age) VALUES ('张三', 25);\n"
            "UPDATE user SET age = 26 WHERE name = '张三';"
        )
        font = QFont("Consolas", 11)
        self.sql_editor.setFont(font)
        self.sql_editor.setMinimumHeight(180)
        
        # 应用 SQL 语法高亮
        self.sql_highlighter = SQLHighlighter(self.sql_editor.document())
        
        layout.addWidget(self.sql_editor)
        
        # 连接状态标签
        self.connection_status = QLabel("未连接")
        self.connection_status.setStyleSheet(
            "QLabel { color: #666; padding: 5px; background-color: #f0f0f0; border-radius: 3px; }"
        )
        layout.addWidget(self.connection_status)
        
        self.setLayout(layout)
    
    def get_sql_text(self):
        """获取 SQL 文本"""
        cursor = self.sql_editor.textCursor()
        if cursor.hasSelection():
            return cursor.selectedText().replace('\u2029', '\n')
        else:
            return self.sql_editor.toPlainText()
    
    def set_sql_text(self, text):
        """设置 SQL 文本"""
        self.sql_editor.setPlainText(text)
    
    def execute_query(self):
        """执行查询"""
        sql_text = self.get_sql_text().strip()
        if not sql_text:
            QMessageBox.warning(self, "警告", "请输入 SQL 查询")
            return
        
        # 发射执行信号
        self.execute_requested.emit(self, sql_text)
    
    def insert_snippet(self):
        """插入片段"""
        index = self.snippet_combo.currentIndex()
        if index <= 0:
            return
        
        data = self.snippet_combo.itemData(index)
        if not data:
            return
        
        snippet_id, snippet_content = data
        
        cursor = self.sql_editor.textCursor()
        cursor.insertText(snippet_content)
        
        self.snippet_combo.setCurrentIndex(0)
    
    def manage_snippets(self):
        """管理片段"""
        # 查找主窗口
        main_window = self.get_main_window()
        if main_window:
            main_window.manage_snippets()
    
    def save_task(self):
        """保存任务"""
        # 查找主窗口
        main_window = self.get_main_window()
        if main_window:
            main_window.save_sql_task_from_tab(self)
    
    def get_main_window(self):
        """获取主窗口引用"""
        widget = self
        while widget:
            widget = widget.parent()
            if widget and widget.__class__.__name__ == 'MainWindow':
                return widget
        return None
    
    def update_connection_status(self, status_text):
        """更新连接状态"""
        self.connection_status.setText(status_text)
    
    def load_snippets(self, snippets):
        """加载片段列表"""
        self.snippet_combo.clear()
        self.snippet_combo.addItem("-- 选择常用片段 --")
        
        for snippet in snippets:
            if isinstance(snippet, dict):
                snippet_id = snippet.get('id')
                name = snippet.get('snippet_name', '')
                content = snippet.get('snippet_content', '')
            else:
                # 兼容元组格式
                snippet_id, name, content = snippet
            
            self.snippet_combo.addItem(name, (snippet_id, content))
    
    def set_result_tabs(self, result_tabs):
        """设置结果标签页容器"""
        self.result_tabs = result_tabs
