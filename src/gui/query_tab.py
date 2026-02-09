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
    cancel_requested = pyqtSignal()  # 取消查询

    def __init__(self, tab_name="查询", parent=None):
        super().__init__(parent)
        self.tab_name = tab_name
        self.result_tabs = None  # 结果标签页容器
        self.worker = None  # 当前执行的工作线程
        self.connection_name = None
        self.database_name = None
        self.auto_title = True
        self.title_index = None
        self.snippets_label = None
        self.sql_label = None
        self.insert_snippet_btn = None
        self.manage_snippet_btn = None
        self.save_task_btn = None
        self.cancel_btn = None
        self.tasks_label = None
        self.task_combo = None
        self.load_task_btn = None
        self.manage_task_btn = None
        self.init_ui()

    def tr(self, key, *args):
        main_window = self.get_main_window()
        if main_window:
            return main_window.tr(key, *args)
        return key

    def apply_translations(self):
        if self.snippets_label:
            self.snippets_label.setText(self.tr('query_tab_snippets'))
        if self.snippet_combo and self.snippet_combo.count() > 0:
            self.snippet_combo.setItemText(0, self.tr('query_tab_select_snippet'))
        if self.insert_snippet_btn:
            self.insert_snippet_btn.setText(self.tr('query_tab_insert'))
        if self.manage_snippet_btn:
            self.manage_snippet_btn.setText(self.tr('query_tab_manage'))
        if self.tasks_label:
            self.tasks_label.setText(self.tr('query_tab_tasks'))
        if self.task_combo and self.task_combo.count() > 0:
            self.task_combo.setItemText(0, self.tr('query_tab_select_task'))
        if self.load_task_btn:
            self.load_task_btn.setText(self.tr('query_tab_load'))
        if self.manage_task_btn:
            self.manage_task_btn.setText(self.tr('query_tab_manage'))
        if self.execute_btn:
            self.execute_btn.setText(self.tr('query_tab_execute_f5'))
        if self.save_task_btn:
            self.save_task_btn.setText(self.tr('query_tab_save_task'))
        if self.sql_label:
            self.sql_label.setText(self.tr('query_tab_sql_label'))
        if self.sql_editor:
            self.sql_editor.setPlaceholderText(self.tr('query_tab_sql_placeholder'))
        if self.connection_status and self.connection_status.text() in ['未连接', 'Not connected', '未接続']:
            self.connection_status.setText(self.tr('query_tab_connection_not_connected'))

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)

        # 顶部工具栏
        toolbar = QHBoxLayout()

        # 常用片段选择
        self.snippets_label = QLabel(self.tr('query_tab_snippets'))
        toolbar.addWidget(self.snippets_label)
        self.snippet_combo = QComboBox()
        self.snippet_combo.setMinimumWidth(200)
        self.snippet_combo.addItem(self.tr('query_tab_select_snippet'))
        toolbar.addWidget(self.snippet_combo)

        self.insert_snippet_btn = QPushButton(self.tr('query_tab_insert'))
        self.insert_snippet_btn.clicked.connect(self.insert_snippet)
        toolbar.addWidget(self.insert_snippet_btn)

        self.manage_snippet_btn = QPushButton(self.tr('query_tab_manage'))
        self.manage_snippet_btn.clicked.connect(self.manage_snippets)
        toolbar.addWidget(self.manage_snippet_btn)

        # 分隔线
        toolbar.addWidget(QWidget())
        toolbar.addSpacing(10)

        # 任务选择
        self.tasks_label = QLabel(self.tr('query_tab_tasks'))
        toolbar.addWidget(self.tasks_label)
        self.task_combo = QComboBox()
        self.task_combo.setMinimumWidth(200)
        self.task_combo.addItem(self.tr('query_tab_select_task'))
        toolbar.addWidget(self.task_combo)

        self.load_task_btn = QPushButton(self.tr('query_tab_load'))
        self.load_task_btn.clicked.connect(self.load_task)
        toolbar.addWidget(self.load_task_btn)

        self.manage_task_btn = QPushButton(self.tr('query_tab_manage'))
        self.manage_task_btn.clicked.connect(self.manage_tasks)
        toolbar.addWidget(self.manage_task_btn)

        toolbar.addStretch()

        # 取消按钮（默认隐藏）
        self.cancel_btn = QPushButton(self.tr('query_tab_cancel'))
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_query)
        toolbar.addWidget(self.cancel_btn)

        # 执行按钮
        self.execute_btn = QPushButton(self.tr('query_tab_execute_f5'))
        self.execute_btn.clicked.connect(self.execute_query)
        toolbar.addWidget(self.execute_btn)

        # 保存任务按钮
        self.save_task_btn = QPushButton(self.tr('query_tab_save_task'))
        self.save_task_btn.clicked.connect(self.save_task)
        toolbar.addWidget(self.save_task_btn)

        layout.addLayout(toolbar)
        
        # SQL 编辑器区域
        self.sql_label = QLabel(self.tr('query_tab_sql_label'))
        layout.addWidget(self.sql_label)
        
        # 导入 SQLEditorWithLineNumbers
        from .main_window import SQLEditorWithLineNumbers
        self.sql_editor = SQLEditorWithLineNumbers()
        self.sql_editor.setPlaceholderText(self.tr('query_tab_sql_placeholder'))
        font = QFont("Consolas", 11)
        self.sql_editor.setFont(font)
        self.sql_editor.setMinimumHeight(180)
        
        # 应用 SQL 语法高亮
        self.sql_highlighter = SQLHighlighter(self.sql_editor.document())
        
        layout.addWidget(self.sql_editor)
        
        # 连接状态标签
        self.connection_status = QLabel(self.tr('query_tab_connection_not_connected'))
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
        main_window = self.get_main_window()
        if main_window and hasattr(main_window, 'activate_query_tab_connection'):
            if not main_window.activate_query_tab_connection(self, show_message=True):
                return

        sql_text = self.get_sql_text().strip()
        if not sql_text:
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('msg_no_sql'))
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

    def focusInEvent(self, event):
        super().focusInEvent(event)
        main_window = self.get_main_window()
        if main_window and hasattr(main_window, 'activate_query_tab_connection'):
            main_window.activate_query_tab_connection(self, show_message=False)
    
    def load_snippets(self, snippets):
        """加载片段列表"""
        self.snippet_combo.clear()
        self.snippet_combo.addItem(self.tr('query_tab_select_snippet'))
        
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

    def set_worker(self, worker):
        """设置当前工作线程"""
        self.worker = worker
        if worker:
            self.execute_btn.setEnabled(False)
        else:
            self.execute_btn.setEnabled(True)

    def cancel_query(self):
        """取消查询"""
        if self.worker:
            self.worker.stop()
            self.cancel_requested.emit()

    def load_task(self):
        """加载选中的任务"""
        index = self.task_combo.currentIndex()
        if index <= 0:
            return

        task_name = self.task_combo.itemData(index)
        if not task_name:
            return

        main_window = self.get_main_window()
        if main_window and hasattr(main_window, 'config_manager'):
            task_data = main_window.config_manager.get_sql_task(task_name)
            if task_data:
                self.set_sql_text(task_data.get('sql_content', ''))
                self.task_combo.setCurrentIndex(0)

    def manage_tasks(self):
        """管理任务"""
        main_window = self.get_main_window()
        if main_window and hasattr(main_window, 'manage_sql_tasks'):
            main_window.manage_sql_tasks()

    def load_tasks(self, tasks):
        """加载任务列表"""
        self.task_combo.clear()
        self.task_combo.addItem(self.tr('query_tab_select_task'))

        for task in tasks:
            task_name = task.get('task_name', '')
            if task_name:
                self.task_combo.addItem(task_name, task_name)
