"""
SQL 语法高亮器
为 SQL 编辑器提供语法高亮功能
"""
from PyQt5.QtCore import QRegExp
from PyQt5.QtGui import QColor, QTextCharFormat, QFont, QSyntaxHighlighter


class SQLHighlighter(QSyntaxHighlighter):
    """SQL 语法高亮器"""

    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 定义高亮规则
        self.highlighting_rules = []
        
        # SQL 关键字格式（蓝色加粗）
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#0000FF"))
        keyword_format.setFontWeight(QFont.Bold)
        
        # SQL 关键字列表
        keywords = [
            # DQL
            "SELECT", "FROM", "WHERE", "ORDER BY", "GROUP BY", "HAVING",
            "JOIN", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN",
            "ON", "AS", "DISTINCT", "LIMIT", "OFFSET",
            # DML
            "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE",
            "REPLACE",
            # DDL
            "CREATE", "TABLE", "DATABASE", "INDEX", "VIEW", "DROP",
            "ALTER", "TRUNCATE", "RENAME",
            # 约束
            "PRIMARY KEY", "FOREIGN KEY", "UNIQUE", "NOT NULL", "DEFAULT",
            "CHECK", "CONSTRAINT",
            # 数据类型
            "INT", "INTEGER", "VARCHAR", "CHAR", "TEXT", "DATE", "DATETIME",
            "TIMESTAMP", "DECIMAL", "FLOAT", "DOUBLE", "BOOLEAN", "BLOB",
            # 其他关键字
            "AND", "OR", "NOT", "IN", "LIKE", "BETWEEN", "IS", "NULL",
            "EXISTS", "CASE", "WHEN", "THEN", "ELSE", "END",
            "UNION", "ALL", "ANY", "SOME",
            # 函数
            "COUNT", "SUM", "AVG", "MAX", "MIN", "CONCAT", "SUBSTRING",
            "UPPER", "LOWER", "TRIM", "NOW", "CURRENT_TIMESTAMP",
            # 其他
            "SHOW", "DESCRIBE", "DESC", "EXPLAIN", "USE",
        ]
        
        # 为每个关键字创建规则（不区分大小写）
        for keyword in keywords:
            pattern = QRegExp(f"\\b{keyword}\\b", Qt.CaseInsensitive)
            self.highlighting_rules.append((pattern, keyword_format))
        
        # 字符串格式（红色）
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#DD0000"))
        self.highlighting_rules.append((QRegExp("'[^']*'"), string_format))
        self.highlighting_rules.append((QRegExp('"[^"]*"'), string_format))
        
        # 数字格式（深绿色）
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#008000"))
        self.highlighting_rules.append((QRegExp("\\b[0-9]+\\.?[0-9]*\\b"), number_format))
        
        # 注释格式（灰色斜体）
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#808080"))
        comment_format.setFontItalic(True)
        self.highlighting_rules.append((QRegExp("--[^\n]*"), comment_format))
        
        # 多行注释
        self.multi_line_comment_format = QTextCharFormat()
        self.multi_line_comment_format.setForeground(QColor("#808080"))
        self.multi_line_comment_format.setFontItalic(True)
        
        self.comment_start_expression = QRegExp("/\\*")
        self.comment_end_expression = QRegExp("\\*/")

    def highlightBlock(self, text):
        """高亮一个文本块"""
        # 应用单行规则
        for pattern, format in self.highlighting_rules:
            expression = QRegExp(pattern)
            index = expression.indexIn(text)
            while index >= 0:
                length = expression.matchedLength()
                self.setFormat(index, length, format)
                index = expression.indexIn(text, index + length)
        
        # 处理多行注释
        self.setCurrentBlockState(0)
        
        start_index = 0
        if self.previousBlockState() != 1:
            start_index = self.comment_start_expression.indexIn(text)
        
        while start_index >= 0:
            end_index = self.comment_end_expression.indexIn(text, start_index)
            
            if end_index == -1:
                self.setCurrentBlockState(1)
                comment_length = len(text) - start_index
            else:
                comment_length = end_index - start_index + self.comment_end_expression.matchedLength()
            
            self.setFormat(start_index, comment_length, self.multi_line_comment_format)
            start_index = self.comment_start_expression.indexIn(text, start_index + comment_length)


# 需要导入 Qt
from PyQt5.QtCore import Qt
