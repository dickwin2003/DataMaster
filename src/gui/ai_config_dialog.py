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
    
    # AI 供应商预设
    PROVIDERS = {
        "OpenAI": {
            "url": "https://api.openai.com/v1/chat/completions",
            "models": ["gpt-4", "gpt-4-turbo", "gpt-4o", "gpt-3.5-turbo"]
        },
        "DeepSeek": {
            "url": "https://api.deepseek.com/v1/chat/completions",
            "models": ["deepseek-chat", "deepseek-coder"]
        },
        "智谱 GLM": {
            "url": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            "models": ["glm-4", "glm-4-plus", "glm-3-turbo"]
        },
        "Grok (xAI)": {
            "url": "https://api.x.ai/v1/chat/completions",
            "models": ["grok-beta", "grok-vision-beta"]
        },
        "Google Gemini": {
            "url": "https://generativelanguage.googleapis.com/v1beta/chat/completions",
            "models": ["gemini-pro", "gemini-pro-vision"]
        },
        "OpenRouter": {
            "url": "https://openrouter.ai/api/v1/chat/completions",
            "models": ["openai/gpt-4", "anthropic/claude-3-opus", "google/gemini-pro"]
        },
        "自定义": {
            "url": "",
            "models": []
        }
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_manager = ConfigManager()
        self.config = self.load_config()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("AI 配置")
        self.setModal(True)
        self.resize(550, 350)

        layout = QVBoxLayout()

        # 说明
        info_label = QLabel("配置 AI 模型以启用智能 SQL 生成功能")
        info_label.setStyleSheet("color: #666; padding: 5px;")
        layout.addWidget(info_label)

        # 表单
        form_layout = QFormLayout()

        # 供应商选择
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(self.PROVIDERS.keys()))
        self.provider_combo.currentTextChanged.connect(self.on_provider_changed)
        form_layout.addRow("供应商:", self.provider_combo)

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
        current_model = self.config.get('model', 'gpt-3.5-turbo')
        self.model_combo.setCurrentText(current_model)
        form_layout.addRow("模型:", self.model_combo)
        
        # 根据当前 URL 自动选择供应商
        self.auto_select_provider()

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
    
    def on_provider_changed(self, provider_name):
        """供应商改变时更新 URL 和模型列表"""
        if provider_name in self.PROVIDERS:
            provider = self.PROVIDERS[provider_name]
            
            # 更新 URL（如果不是自定义）
            if provider_name != "自定义":
                self.api_url_input.setText(provider["url"])
            
            # 更新模型列表
            self.model_combo.clear()
            if provider["models"]:
                self.model_combo.addItems(provider["models"])
            else:
                # 自定义供应商，添加常见模型
                self.model_combo.addItems([
                    "gpt-4",
                    "gpt-3.5-turbo",
                    "deepseek-chat",
                    "glm-4"
                ])
    
    def auto_select_provider(self):
        """根据当前 URL 自动选择供应商"""
        current_url = self.api_url_input.text()
        
        for provider_name, provider_info in self.PROVIDERS.items():
            if provider_info["url"] and provider_info["url"] in current_url:
                self.provider_combo.setCurrentText(provider_name)
                # 加载该供应商的模型列表
                if provider_info["models"]:
                    self.model_combo.clear()
                    self.model_combo.addItems(provider_info["models"])
                return
        
        # 如果没有匹配，选择"自定义"
        self.provider_combo.setCurrentText("自定义")
        self.model_combo.clear()
        self.model_combo.addItems([
            "gpt-4",
            "gpt-3.5-turbo",
            "deepseek-chat",
            "glm-4"
        ])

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
