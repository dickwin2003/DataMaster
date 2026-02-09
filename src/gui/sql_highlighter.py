"""
SQL 语法高亮器
为 SQL 编辑器提供语法高亮功能
支持分类着色：关键字、函数、数据类型、运算符、字符串、数字、注释、标识符
"""
from PyQt5.QtCore import QRegExp, Qt
from PyQt5.QtGui import QColor, QTextCharFormat, QFont, QSyntaxHighlighter


# SQL 关键字（蓝色加粗）
SQL_KEYWORDS = [
    "SELECT", "FROM", "WHERE", "ORDER", "BY", "GROUP", "HAVING",
    "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "OUTER", "CROSS", "NATURAL",
    "ON", "AS", "DISTINCT", "LIMIT", "OFFSET", "FETCH", "NEXT", "ROWS", "ONLY",
    "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE", "MERGE", "UPSERT",
    "REPLACE", "OVERWRITE",
    "CREATE", "TABLE", "DATABASE", "SCHEMA", "INDEX", "VIEW", "DROP",
    "ALTER", "TRUNCATE", "RENAME", "ADD", "COLUMN", "MODIFY", "CHANGE",
    "PRIMARY", "KEY", "FOREIGN", "UNIQUE", "REFERENCES",
    "NOT", "NULL", "DEFAULT", "CHECK", "CONSTRAINT", "AUTO_INCREMENT",
    "AND", "OR", "IN", "LIKE", "ILIKE", "BETWEEN", "IS", "RLIKE", "REGEXP",
    "EXISTS", "CASE", "WHEN", "THEN", "ELSE", "END",
    "UNION", "ALL", "ANY", "SOME", "EXCEPT", "INTERSECT", "MINUS",
    "ASC", "DESC", "NULLS", "FIRST", "LAST",
    "SHOW", "DESCRIBE", "EXPLAIN", "USE", "WITH", "RECURSIVE",
    "IF", "TEMPORARY", "TEMP", "MATERIALIZED",
    "GRANT", "REVOKE", "DENY", "COMMIT", "ROLLBACK", "SAVEPOINT",
    "BEGIN", "TRANSACTION", "START", "WORK", "LOCK", "UNLOCK",
    "PARTITION", "PARTITIONED", "DISTRIBUTED",
    "OVER", "WINDOW", "RANGE", "UNBOUNDED", "PRECEDING", "FOLLOWING", "CURRENT", "ROW",
    "PIVOT", "UNPIVOT", "LATERAL", "TABLESAMPLE",
    "TOP", "PERCENT", "TIES",
    "HAVING", "GROUPING", "SETS", "CUBE", "ROLLUP",
]

# SQL 内置函数（紫色）
SQL_FUNCTIONS = [
    # 聚合
    "COUNT", "SUM", "AVG", "MAX", "MIN", "GROUP_CONCAT", "STRING_AGG",
    "ARRAY_AGG", "COLLECT_LIST", "COLLECT_SET",
    # 字符串
    "CONCAT", "CONCAT_WS", "SUBSTRING", "SUBSTR", "UPPER", "LOWER",
    "TRIM", "LTRIM", "RTRIM", "REPLACE", "REVERSE", "LENGTH", "LEN",
    "CHAR_LENGTH", "CHARACTER_LENGTH", "POSITION", "LOCATE", "INSTR",
    "LEFT", "RIGHT", "LPAD", "RPAD", "REPEAT", "SPACE",
    "FORMAT", "PRINTF", "SPLIT_PART",
    # 数学
    "ABS", "CEIL", "CEILING", "FLOOR", "ROUND", "TRUNCATE", "MOD",
    "POWER", "SQRT", "LOG", "LOG2", "LOG10", "LN", "EXP",
    "SIGN", "PI", "RAND", "RANDOM",
    # 日期时间
    "NOW", "CURRENT_TIMESTAMP", "CURRENT_DATE", "CURRENT_TIME",
    "CURDATE", "CURTIME", "SYSDATE", "GETDATE", "GETUTCDATE",
    "DATE_FORMAT", "DATE_ADD", "DATE_SUB", "DATEDIFF", "TIMESTAMPDIFF",
    "DATEADD", "DATEPART", "DATENAME",
    "YEAR", "MONTH", "DAY", "HOUR", "MINUTE", "SECOND",
    "DAYOFWEEK", "DAYOFYEAR", "WEEK", "QUARTER",
    "STR_TO_DATE", "TO_DATE", "TO_CHAR", "TO_TIMESTAMP",
    "EXTRACT", "EPOCH",
    # 转换
    "CAST", "CONVERT", "COALESCE", "NULLIF", "IFNULL", "ISNULL", "NVL", "NVL2",
    "IF", "IIF", "DECODE",
    # 窗口函数
    "ROW_NUMBER", "RANK", "DENSE_RANK", "NTILE",
    "LAG", "LEAD", "FIRST_VALUE", "LAST_VALUE", "NTH_VALUE",
    "CUME_DIST", "PERCENT_RANK",
    # JSON
    "JSON_EXTRACT", "JSON_VALUE", "JSON_QUERY", "JSON_ARRAY", "JSON_OBJECT",
    "JSON_LENGTH", "JSON_KEYS", "JSON_CONTAINS",
    # 其他
    "GREATEST", "LEAST", "DISTINCT",
]

# SQL 数据类型（青色）
SQL_TYPES = [
    "INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT",
    "VARCHAR", "CHAR", "NVARCHAR", "NCHAR", "TEXT", "TINYTEXT", "MEDIUMTEXT", "LONGTEXT",
    "CLOB", "NCLOB",
    "DATE", "DATETIME", "TIMESTAMP", "TIME", "INTERVAL",
    "DECIMAL", "NUMERIC", "FLOAT", "DOUBLE", "REAL", "NUMBER",
    "BOOLEAN", "BOOL", "BIT",
    "BLOB", "TINYBLOB", "MEDIUMBLOB", "LONGBLOB", "BINARY", "VARBINARY", "BYTEA",
    "JSON", "JSONB", "XML",
    "UUID", "SERIAL", "BIGSERIAL",
    "ENUM", "ARRAY", "MAP", "STRUCT", "ROW",
    "GEOMETRY", "POINT", "LINESTRING", "POLYGON",
    "STRING", "LARGEINT", "HLL", "BITMAP",
]

# SQL 常量（橙色）
SQL_CONSTANTS = [
    "TRUE", "FALSE", "UNKNOWN",
]


class SQLHighlighter(QSyntaxHighlighter):
    """SQL 语法高亮器 - 多类别着色"""

    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.highlighting_rules = []
        
        # ── SQL 关键字（蓝色加粗）──
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#0000CC"))
        keyword_format.setFontWeight(QFont.Bold)
        for kw in SQL_KEYWORDS:
            self.highlighting_rules.append(
                (QRegExp(f"\\b{kw}\\b", Qt.CaseInsensitive), keyword_format))
        
        # ── SQL 内置函数（紫色）──
        function_format = QTextCharFormat()
        function_format.setForeground(QColor("#8B008B"))
        for fn in SQL_FUNCTIONS:
            self.highlighting_rules.append(
                (QRegExp(f"\\b{fn}(?=\\s*\\()", Qt.CaseInsensitive), function_format))
        
        # ── SQL 数据类型（青色）──
        type_format = QTextCharFormat()
        type_format.setForeground(QColor("#008080"))
        for tp in SQL_TYPES:
            self.highlighting_rules.append(
                (QRegExp(f"\\b{tp}\\b", Qt.CaseInsensitive), type_format))
        
        # ── SQL 常量（橙色）──
        constant_format = QTextCharFormat()
        constant_format.setForeground(QColor("#D2691E"))
        constant_format.setFontWeight(QFont.Bold)
        for c in SQL_CONSTANTS:
            self.highlighting_rules.append(
                (QRegExp(f"\\b{c}\\b", Qt.CaseInsensitive), constant_format))
        
        # ── 运算符（深红色）──
        operator_format = QTextCharFormat()
        operator_format.setForeground(QColor("#CC0000"))
        self.highlighting_rules.append(
            (QRegExp("[=<>!]+|\\|\\||&&|<>|!=|>=|<=|\\+|-|\\*|/|%"), operator_format))
        
        # ── 反引号标识符（深青色）──
        backtick_format = QTextCharFormat()
        backtick_format.setForeground(QColor("#2E8B57"))
        self.highlighting_rules.append(
            (QRegExp("`[^`]*`"), backtick_format))
        
        # ── 方括号标识符（深青色）──
        self.highlighting_rules.append(
            (QRegExp("\\[[^\\]]*\\]"), backtick_format))
        
        # ── 数字（深绿色）──
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#098658"))
        self.highlighting_rules.append(
            (QRegExp("\\b[0-9]+\\.?[0-9]*([eE][+-]?[0-9]+)?\\b"), number_format))
        
        # ── 字符串 '...'（棕红色）──
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#A31515"))
        self.highlighting_rules.append((QRegExp("'[^']*'"), string_format))
        self.highlighting_rules.append((QRegExp('"[^"]*"'), string_format))
        
        # ── 单行注释（灰色斜体）──
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#808080"))
        comment_format.setFontItalic(True)
        self.highlighting_rules.append((QRegExp("--[^\n]*"), comment_format))
        self.highlighting_rules.append((QRegExp("#[^\n]*"), comment_format))
        
        # ── 多行注释 ──
        self.multi_line_comment_format = QTextCharFormat()
        self.multi_line_comment_format.setForeground(QColor("#808080"))
        self.multi_line_comment_format.setFontItalic(True)
        
        self.comment_start_expression = QRegExp("/\\*")
        self.comment_end_expression = QRegExp("\\*/")

    def highlightBlock(self, text):
        """高亮一个文本块"""
        # 应用单行规则
        for pattern, fmt in self.highlighting_rules:
            expression = QRegExp(pattern)
            index = expression.indexIn(text)
            while index >= 0:
                length = expression.matchedLength()
                self.setFormat(index, length, fmt)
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
