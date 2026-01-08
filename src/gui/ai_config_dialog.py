"""
AI 配置对话框
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, 
    QPushButton, QHBoxLayout, QComboBox, QLabel, QMessageBox
)
from PyQt5.QtCore import Qt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config_manager import ConfigManager


class AIConfigDialog(QDialog):
    """AI 配置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_manager = ConfigManager()
        self.config = self.load_config()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("AI 配置")
        self.setModal(True)
        self.resize(500, 300)

        layout = QVBoxLayout()

        # 说明
        info_label = QLabel("配置 AI 模型以启用智能 SQL 生成功能")
        info_label.setStyleSheet("color: #666; padding: 5px;")
        layout.addWidget(info_label)

        # 表单
        form_layout = QFormLayout()

        # API URL
        self.api_url_input = QLineEdit(self.config.get('api_url', 'https://api.openai.com/v1/chat/completions'))
        self.api_url_input.setPlaceholderText("例如: https://api.openai.com/v1/chat/completions")
        form_layout.addRow("API URL:", self.api_url_input)

        # API Key
        self.api_key_input = QLineEdit(self.config.get('api_key', ''))
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setPlaceholderText("输入您的 API Key")
        form_layout.addRow("API Key:", self.api_key_input)

        # 模型
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems([
            "gpt-4",
            "gpt-4-turbo",
            "gpt-3.5-turbo",
            "deepseek-chat",
            "qwen-plus",
            "glm-4"
        ])
        current_model = self.config.get('model', 'gpt-3.5-turbo')
        self.model_combo.setCurrentText(current_model)
        form_layout.addRow("模型:", self.model_combo)

        layout.addLayout(form_layout)

        # 测试按钮
        test_btn = QPushButton("测试连接")
        test_btn.clicked.connect(self.test_connection)
        layout.addWidget(test_btn)

        # 按钮
        buttons = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.save_and_accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(ok_btn)
        buttons.addWidget(cancel_btn)

        layout.addLayout(buttons)
        self.setLayout(layout)

    def test_connection(self):
        """测试 AI API 连接"""
        from core.ai_sql_generator import AISQLGenerator
        
        api_url = self.api_url_input.text().strip()
        api_key = self.api_key_input.text().strip()
        model = self.model_combo.currentText().strip()

        if not api_url or not api_key:
            QMessageBox.warning(self, "警告", "请填写 API URL 和 API Key")
            return

        try:
            generator = AISQLGenerator(api_url, api_key, model)
            success, message = generator.test_connection()
            
            if success:
                QMessageBox.information(self, "成功", message)
            else:
                QMessageBox.critical(self, "失败", message)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"测试失败: {str(e)}")

    def save_and_accept(self):
        """保存配置并关闭"""
        config = {
            'api_url': self.api_url_input.text().strip(),
            'api_key': self.api_key_input.text().strip(),
            'model': self.model_combo.currentText().strip()
        }
        
        self.save_config(config)
        self.accept()

    def load_config(self) -> dict:
        """从 SQLite 数据库加载配置"""
        config = self.config_manager.get_ai_config()
        return config if config else {}

    def save_config(self, config: dict):
        """保存配置到 SQLite 数据库"""
        self.config_manager.save_ai_config(config)

    def get_config(self) -> dict:
        """获取配置"""
        return self.load_config()
