"""
启动 SQLiteStudio 风格的主窗口
"""
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from PyQt5.QtWidgets import QApplication
from gui.main_window_sqlitestudio import SQLiteStudioMainWindow

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = SQLiteStudioMainWindow()
    window.show()
    sys.exit(app.exec_())
