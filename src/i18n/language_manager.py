"""
语言管理器 - 处理国际化
"""
import json
import os
from pathlib import Path
from .translations import TRANSLATIONS


class LanguageManager:
    """语言管理器"""
    
    def __init__(self):
        self.current_language = 'zh_CN'  # 默认中文
        self.config_file = Path.home() / '.data_tool' / 'language.json'
        self.load_language_preference()
    
    def load_language_preference(self):
        """加载语言偏好设置"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.current_language = config.get('language', 'zh_CN')
        except Exception:
            pass
    
    def save_language_preference(self):
        """保存语言偏好设置"""
        try:
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump({'language': self.current_language}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    
    def set_language(self, language_code):
        """设置当前语言"""
        if language_code in TRANSLATIONS:
            self.current_language = language_code
            self.save_language_preference()
            return True
        return False
    
    def get_language(self):
        """获取当前语言代码"""
        return self.current_language
    
    def tr(self, key, *args):
        """翻译文本
        
        Args:
            key: 翻译键
            *args: 格式化参数
            
        Returns:
            翻译后的文本
        """
        translations = TRANSLATIONS.get(self.current_language, TRANSLATIONS['zh_CN'])
        text = translations.get(key, key)
        
        # 如果有格式化参数，进行格式化
        if args:
            try:
                text = text.format(*args)
            except Exception:
                pass
        
        return text
    
    def get_available_languages(self):
        """获取可用的语言列表"""
        return [
            ('zh_CN', self.tr('language_chinese')),
            ('en_US', self.tr('language_english')),
            ('ja_JP', self.tr('language_japanese'))
        ]

    def translate(self, key, *args):
        """翻译方法（别名，用于简化调用）"""
        return self.tr(key, *args)


# 创建全局实例
language_manager = LanguageManager()
