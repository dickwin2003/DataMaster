"""
AI 配置对话框
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QPushButton, QHBoxLayout, QComboBox, QLabel, QMessageBox
)
from PyQt5.QtCore import Qt
import sys
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.config_manager import ConfigManager
from i18n.language_manager import language_manager


class AIConfigDialog(QDialog):
    """AI 配置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_manager = ConfigManager()
        self.config = self.load_config()
        self.init_ui()

    def tr(self, text):
        """翻译方法"""
        return language_manager.translate(text)

    def init_ui(self):
        self.setWindowTitle(self.tr('ai_config_title'))
        self.setModal(True)
        self.resize(550, 350)

        layout = QVBoxLayout()

        # 说明
        info_label = QLabel(self.tr('ai_config_info'))
        info_label.setStyleSheet("color: #666; padding: 5px;")
        layout.addWidget(info_label)

        # 表单
        form_layout = QFormLayout()

        # AI 供应商预设
        providers = {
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
            self.tr('ai_config_provider_custom'): {
                "url": "",
                "models": []
            }
        }

        # 供应商选择
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(providers.keys()))
        self.provider_combo.currentTextChanged.connect(self.on_provider_changed)
        form_layout.addRow(self.tr('ai_config_provider'), self.provider_combo)

        # API URL
        self.api_url_input = QLineEdit(self.config.get('api_url', 'https://api.openai.com/v1/chat/completions'))
        self.api_url_input.setPlaceholderText(self.tr('ai_config_url_placeholder'))
        form_layout.addRow(self.tr('ai_config_api_url'), self.api_url_input)

        # API Key
        self.api_key_input = QLineEdit(self.config.get('api_key', ''))
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setPlaceholderText(self.tr('ai_config_key_placeholder'))
        form_layout.addRow(self.tr('ai_config_api_key'), self.api_key_input)

        # 模型
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        current_model = self.config.get('model', 'gpt-3.5-turbo')
        self.model_combo.setCurrentText(current_model)
        form_layout.addRow(self.tr('ai_config_model'), self.model_combo)

        # 保存 providers 供后续使用
        self.providers = providers

        # 根据当前 URL 自动选择供应商
        self.auto_select_provider()

        layout.addLayout(form_layout)

        # 测试按钮
        test_btn = QPushButton(self.tr('ai_config_test_connection'))
        test_btn.clicked.connect(self.test_connection)
        layout.addWidget(test_btn)

        # 按钮
        buttons = QHBoxLayout()
        ok_btn = QPushButton(self.tr('ok'))
        ok_btn.clicked.connect(self.save_and_accept)
        cancel_btn = QPushButton(self.tr('cancel'))
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(ok_btn)
        buttons.addWidget(cancel_btn)

        layout.addLayout(buttons)
        self.setLayout(layout)

    def on_provider_changed(self, provider_name):
        """供应商改变时更新 URL 和模型列表"""
        if provider_name in self.providers:
            provider = self.providers[provider_name]

            # 更新 URL（如果不是自定义）
            custom_label = self.tr('ai_config_provider_custom')
            if provider_name != custom_label and provider_name != "自定义":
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

        for provider_name, provider_info in self.providers.items():
            if provider_info["url"] and provider_info["url"] in current_url:
                self.provider_combo.setCurrentText(provider_name)
                # 加载该供应商的模型列表
                if provider_info["models"]:
                    self.model_combo.clear()
                    self.model_combo.addItems(provider_info["models"])
                return

        # 如果没有匹配，选择"自定义"
        custom_label = self.tr('ai_config_provider_custom')
        self.provider_combo.setCurrentText(custom_label)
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
            QMessageBox.warning(self, self.tr('dialog_warning'), self.tr('ai_config_warning_fill_fields'))
            return

        try:
            generator = AISQLGenerator(api_url, api_key, model)
            success, message = generator.test_connection()

            if success:
                QMessageBox.information(self, self.tr('ai_config_success'), message + "\n\n" + self.tr('ai_config_success'))
            else:
                QMessageBox.critical(self, self.tr('ai_config_failed'), message)
        except requests.exceptions.Timeout:
            QMessageBox.critical(self, self.tr('ai_config_error'), self.tr('ai_config_test_failed', "Connection timeout"))
        except requests.exceptions.ConnectionError as e:
            QMessageBox.critical(self, self.tr('ai_config_error'), self.tr('ai_config_test_failed', f"Connection error: {str(e)}"))
        except Exception as e:
            QMessageBox.critical(self, self.tr('ai_config_error'), self.tr('ai_config_test_failed', str(e)))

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
