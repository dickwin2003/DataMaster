"""
SQLiteStudio 风格的主窗口
完全重新设计的布局：
- 顶部：菜单栏 (Database, Structure, View, Tools, Help)
- 工具栏：图标按钮
- 左侧：简洁的数据库树
- 右侧：多标签页 (Structure, Data, Constraints, Indexes, Triggers, DDL)
- 底部：状态栏
"""
import sys
from pathlib import Path
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
    QLabel, QProgressBar, QMessageBox, QFileDialog, QHeaderView, QMenu,
    QAction, QToolBar, QStatusBar, QTreeWidget, QTreeWidgetItem, QToolButton,
    QLineEdit, QComboBox
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QIcon, QColor, QPixmap, QPainter, QBrush, QPen, QPainterPath

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config_manager import ConfigManager


class SQLiteStudioMainWindow(QMainWindow):
    """SQLiteStudio 风格的主窗口"""
    
    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.connections = {}
        self.current_connector = None
        self.active_connectors = {}
        self.current_table = None
        
        self.init_icons()
        self.init_ui()
        self.load_connections()
    
    def init_icons(self):
        """初始化图标"""
        # 创建数据库图标 (圆柱体)
        def create_database_icon(color, size=16):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            
            painter.setPen(QPen(QColor(color), 1.5))
            painter.setBrush(QBrush(QColor(color).lighter(150)))
            
            # 圆柱体
            painter.drawEllipse(2, 2, size-4, size//3)
            painter.drawRect(2, 2 + size//6, size-4, size//2)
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
            
            painter.drawRect(2, 2, size-4, size-4)
            painter.drawLine(2, 2 + (size-4)//3, size-2, 2 + (size-4)//3)
            painter.drawLine(2, 2 + 2*(size-4)//3, size-2, 2 + 2*(size-4)//3)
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
            
            path = QPainterPath()
            path.moveTo(2, size//2)
            path.quadTo(size//2, 2, size-2, size//2)
            path.quadTo(size//2, size-2, 2, size//2)
            painter.drawPath(path)
            
            painter.setBrush(QBrush(QColor(color)))
            painter.drawEllipse(size//2-2, size//2-2, 4, 4)
            
            painter.end()
            return QIcon(pixmap)
        
        self.icon_database = create_database_icon("#2196F3")
        self.icon_table = create_table_icon("#4CAF50")
        self.icon_view = create_view_icon("#FF9800")
    
    def init_ui(self):
        """初始化 UI - SQLiteStudio 风格"""
        self.setWindowTitle("DataMaster - SQLiteStudio Style")
        self.resize(1400, 900)
        
        # 应用样式表
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QMenuBar {
                background-color: #ffffff;
                border-bottom: 1px solid #e0e0e0;
            }
            QMenuBar::item {
                padding: 5px 10px;
            }
            QMenuBar::item:selected {
                background-color: #e8e8e8;
            }
            QToolBar {
                background-color: #ffffff;
                border-bottom: 1px solid #e0e0e0;
                spacing: 2px;
                padding: 3px;
            }
            QToolButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 3px;
                padding: 4px;
                margin: 1px;
            }
            QToolButton:hover {
                background-color: #e8e8e8;
                border: 1px solid #d0d0d0;
            }
            QToolButton:pressed {
                background-color: #d0d0d0;
            }
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #d0d0d0;
                font-size: 9pt;
            }
            QTreeWidget::item {
                padding: 3px;
            }
            QTreeWidget::item:hover {
                background-color: #f0f0f0;
            }
            QTreeWidget::item:selected {
                background-color: #cce8ff;
                color: #000000;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #e0e0e0;
                border: 1px solid #d0d0d0;
                selection-background-color: #cce8ff;
                selection-color: #000000;
                font-size: 9pt;
            }
            QHeaderView::section {
                background-color: #f8f8f8;
                padding: 5px;
                border: none;
                border-right: 1px solid #e0e0e0;
                border-bottom: 1px solid #d0d0d0;
                font-weight: bold;
            }
            QTabWidget::pane {
                border: 1px solid #d0d0d0;
                background-color: #ffffff;
            }
            QTabBar::tab {
                background-color: #f0f0f0;
                border: 1px solid #d0d0d0;
                border-bottom: none;
                padding: 6px 12px;
                margin-right: 1px;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
                border-bottom: 2px solid #2196F3;
            }
            QStatusBar {
                background-color: #f8f8f8;
                border-top: 1px solid #e0e0e0;
            }
        """)
        
        # 创建菜单栏 - SQLiteStudio 风格
        self.create_menu_bar()
        
        # 创建工具栏 - 图标按钮
        self.create_toolbar()
        
        # 中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 分割器 - 左右布局
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧面板 - 数据库树
        left_panel = self.create_left_panel()
        splitter.addWidget(left_panel)
        
        # 右侧面板 - 多标签页
        right_panel = self.create_right_panel()
        splitter.addWidget(right_panel)
        
        # 设置分割比例 (1:4)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([250, 1000])
        
        main_layout.addWidget(splitter)
        
        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # 添加状态栏信息
        self.db_label = QLabel("No database")
        self.status_bar.addPermanentWidget(self.db_label)
        
        self.status_bar.showMessage("Ready")
    
    def create_menu_bar(self):
        """创建菜单栏 - SQLiteStudio 风格"""
        menubar = self.menuBar()
        
        # Database 菜单
        database_menu = menubar.addMenu("Database")
        database_menu.addAction("Connect to database", self.connect_database)
        database_menu.addAction("Disconnect", self.disconnect_database)
        database_menu.addSeparator()
        database_menu.addAction("Import", self.import_data)
        database_menu.addAction("Export", self.export_data)
        database_menu.addSeparator()
        database_menu.addAction("Exit", self.close)
        
        # Structure 菜单
        structure_menu = menubar.addMenu("Structure")
        structure_menu.addAction("Create table", self.create_table)
        structure_menu.addAction("Edit table", self.edit_table)
        structure_menu.addAction("Delete table", self.delete_table)
        structure_menu.addSeparator()
        structure_menu.addAction("Create view", self.create_view)
        
        # View 菜单
        view_menu = menubar.addMenu("View")
        view_menu.addAction("Refresh", self.refresh_view)
        view_menu.addSeparator()
        view_menu.addAction("Grid view", self.show_grid_view)
        view_menu.addAction("Form view", self.show_form_view)
        
        # Tools 菜单
        tools_menu = menubar.addMenu("Tools")
        tools_menu.addAction("SQL Editor", self.open_sql_editor)
        tools_menu.addAction("Preferences", self.open_preferences)
        
        # Help 菜单
        help_menu = menubar.addMenu("Help")
        help_menu.addAction("About", self.show_about)
    
    def create_toolbar(self):
        """创建工具栏 - 图标按钮"""
        toolbar = QToolBar()
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        # 添加按钮（使用文字，后续可替换为图标）
        add_btn = QToolButton()
        add_btn.setText("➕")
        add_btn.setToolTip("Add row")
        toolbar.addWidget(add_btn)
        
        delete_btn = QToolButton()
        delete_btn.setText("➖")
        delete_btn.setToolTip("Delete row")
        toolbar.addWidget(delete_btn)
        
        toolbar.addSeparator()
        
        refresh_btn = QToolButton()
        refresh_btn.setText("🔄")
        refresh_btn.setToolTip("Refresh")
        refresh_btn.clicked.connect(self.refresh_view)
        toolbar.addWidget(refresh_btn)
        
        toolbar.addSeparator()
        
        commit_btn = QToolButton()
        commit_btn.setText("✓")
        commit_btn.setToolTip("Commit")
        toolbar.addWidget(commit_btn)
        
        rollback_btn = QToolButton()
        rollback_btn.setText("✗")
        rollback_btn.setToolTip("Rollback")
        toolbar.addWidget(rollback_btn)
    
    def create_left_panel(self):
        """创建左侧面板 - 数据库树"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 标题
        header = QLabel("Databases")
        header.setStyleSheet("font-weight: bold; padding: 5px;")
        layout.addWidget(header)
        
        # 过滤输入框
        filter_input = QLineEdit()
        filter_input.setPlaceholderText("Filter by name")
        layout.addWidget(filter_input)
        
        # 数据库树
        self.db_tree = QTreeWidget()
        self.db_tree.setHeaderHidden(True)
        self.db_tree.itemClicked.connect(self.on_tree_item_clicked)
        self.db_tree.itemDoubleClicked.connect(self.on_tree_item_double_clicked)
        layout.addWidget(self.db_tree)
        
        return panel
    
    def create_right_panel(self):
        """创建右侧面板 - 多标签页"""
        # 标签页控件
        self.tab_widget = QTabWidget()
        
        # Structure 标签页
        structure_tab = self.create_structure_tab()
        self.tab_widget.addTab(structure_tab, "Structure")
        
        # Data 标签页
        data_tab = self.create_data_tab()
        self.tab_widget.addTab(data_tab, "Data")
        
        # Constraints 标签页
        constraints_tab = QWidget()
        self.tab_widget.addTab(constraints_tab, "Constraints")
        
        # Indexes 标签页
        indexes_tab = QWidget()
        self.tab_widget.addTab(indexes_tab, "Indexes")
        
        # Triggers 标签页
        triggers_tab = QWidget()
        self.tab_widget.addTab(triggers_tab, "Triggers")
        
        # DDL 标签页
        ddl_tab = QWidget()
        self.tab_widget.addTab(ddl_tab, "DDL")
        
        return self.tab_widget
    
    def create_structure_tab(self):
        """创建 Structure 标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        grid_btn = QPushButton("Grid view")
        grid_btn.setCheckable(True)
        grid_btn.setChecked(True)
        toolbar.addWidget(grid_btn)
        
        form_btn = QPushButton("Form view")
        form_btn.setCheckable(True)
        toolbar.addWidget(form_btn)
        
        toolbar.addStretch()
        
        layout.addLayout(toolbar)
        
        # 表格
        self.structure_table = QTableWidget()
        self.structure_table.setColumnCount(3)
        self.structure_table.setHorizontalHeaderLabels(["Column", "Type", "Constraints"])
        self.structure_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.structure_table)
        
        return widget
    
    def create_data_tab(self):
        """创建 Data 标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        grid_btn = QPushButton("Grid view")
        grid_btn.setCheckable(True)
        grid_btn.setChecked(True)
        toolbar.addWidget(grid_btn)
        
        form_btn = QPushButton("Form view")
        form_btn.setCheckable(True)
        toolbar.addWidget(form_btn)
        
        toolbar.addStretch()
        
        export_btn = QPushButton("Export results")
        toolbar.addWidget(export_btn)
        
        layout.addLayout(toolbar)
        
        # 数据表格
        self.data_table = QTableWidget()
        self.data_table.setShowGrid(True)
        self.data_table.setAlternatingRowColors(True)
        layout.addWidget(self.data_table)
        
        # 行数显示
        self.row_count_label = QLabel("0 rows")
        self.row_count_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.row_count_label)
        
        return widget
    
    def load_connections(self):
        """加载连接配置"""
        try:
            self.connections = self.config_manager.get_all_connections()
            self.refresh_db_tree()
        except Exception as e:
            print(f"加载连接失败: {e}")
    
    def refresh_db_tree(self):
        """刷新数据库树"""
        self.db_tree.clear()
        
        for name, config in self.connections.items():
            # 连接节点
            conn_item = QTreeWidgetItem(self.db_tree)
            conn_item.setText(0, name)
            conn_item.setIcon(0, self.icon_database)
            conn_item.setData(0, Qt.UserRole, {'type': 'connection', 'name': name})
            
            # 添加占位符
            placeholder = QTreeWidgetItem(conn_item)
            placeholder.setHidden(True)
    
    def on_tree_item_clicked(self, item, column):
        """树节点点击事件"""
        data = item.data(0, Qt.UserRole)
        if data and data.get('type') == 'table':
            table_name = data.get('name', '')
            self.current_table = table_name
            self.load_table_data(table_name)
            self.db_label.setText(f"Table: {table_name}")
    
    def on_tree_item_double_clicked(self, item, column):
        """树节点双击事件"""
        data = item.data(0, Qt.UserRole)
        if data and data.get('type') == 'connection':
            # 展开连接，加载数据库对象
            if item.childCount() > 0:
                first_child = item.child(0)
                if first_child.isHidden():
                    self.load_database_objects(item, data['name'])
    
    def load_database_objects(self, parent_item, connection_name):
        """加载数据库对象"""
        parent_item.takeChildren()
        
        # 示例：添加一些表
        tables = ["users", "orders", "products"]
        for table_name in tables:
            table_item = QTreeWidgetItem(parent_item)
            table_item.setText(0, table_name)
            table_item.setIcon(0, self.icon_table)
            table_item.setData(0, Qt.UserRole, {'type': 'table', 'name': table_name})
    
    def load_table_data(self, table_name):
        """加载表数据"""
        # 示例数据
        self.data_table.setRowCount(5)
        self.data_table.setColumnCount(3)
        self.data_table.setHorizontalHeaderLabels(["id", "firstname", "lastname"])
        
        sample_data = [
            ["101", "Roger", "Federer"],
            ["102", "Christiano", "Ronaldo"],
            ["103", "Ussain", "Bolt"],
            ["104", "Sachin", "Tendulkar"],
            ["105", "Saina", "Nehwal"]
        ]
        
        for row_idx, row_data in enumerate(sample_data):
            for col_idx, value in enumerate(row_data):
                item = QTableWidgetItem(value)
                self.data_table.setItem(row_idx, col_idx, item)
        
        self.row_count_label.setText(f"{len(sample_data)} rows")
    
    # 菜单动作的占位方法
    def connect_database(self): pass
    def disconnect_database(self): pass
    def import_data(self): pass
    def export_data(self): pass
    def create_table(self): pass
    def edit_table(self): pass
    def delete_table(self): pass
    def create_view(self): pass
    def refresh_view(self): 
        self.refresh_db_tree()
    def show_grid_view(self): pass
    def show_form_view(self): pass
    def open_sql_editor(self): pass
    def open_preferences(self): pass
    def show_about(self): 
        QMessageBox.about(self, "About", "DataMaster - SQLiteStudio Style\nVersion 1.0")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = SQLiteStudioMainWindow()
    window.show()
    sys.exit(app.exec_())
