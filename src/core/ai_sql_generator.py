"""
AI SQL 生成器
使用 AI 模型根据自然语言生成 SQL 查询
"""
import json
import requests
from typing import Optional, Dict, Any, List


class AISQLGenerator:
    """AI SQL 生成器"""

    def __init__(self, api_url: str, api_key: str, model: str = "gpt-3.5-turbo"):
        """
        初始化 AI SQL 生成器

        Args:
            api_url: API 端点 URL
            api_key: API 密钥
            model: 模型名称
        """
        self.api_url = api_url
        self.api_key = api_key
        self.model = model

    def generate_sql(self,
                     prompt: str,
                     schema_info: Dict[str, List[str]] = None,
                     database_type: str = "MySQL"):
        """
        根据自然语言提示生成 SQL

        Args:
            prompt: 用户的自然语言查询
            schema_info: 数据库架构信息 {table_name: [column1, column2, ...]}
            database_type: 数据库类型

        Returns:
            (是否成功, SQL语句或错误信息)
        """
        try:
            # 构建系统提示
            system_prompt = self._build_system_prompt(schema_info, database_type)
            
            # 调用 AI API
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            data = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 2000  # 增加以支持更复杂的 SQL
            }
            
            response = requests.post(
                self.api_url,
                headers=headers,
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                raw_content = result['choices'][0]['message']['content'].strip()

                # 调试：打印原始响应
                print(f"[AI SQL Generator] Raw response: {raw_content[:200]}...")

                # 清理 SQL（移除代码块标记）
                sql = self._clean_sql(raw_content)

                # 检查清理后的 SQL 是否有效
                if not sql or sql == ';':
                    return False, "AI 未能生成有效的 SQL 语句，请尝试更详细的描述"

                return True, sql
            else:
                return False, f"API 错误: {response.status_code} - {response.text}"
                
        except Exception as e:
            return False, f"生成 SQL 失败: {str(e)}"

    def _build_system_prompt(self, schema_info: Dict[str, List[str]], database_type: str) -> str:
        """构建系统提示"""
        prompt = f"""你是一个专业的 {database_type} SQL 专家。你的任务是根据用户的自然语言描述生成准确的 SQL 查询语句。

**重要规则:**
1. **只返回 SQL 语句，不要有任何解释、说明或额外文字**
2. 不要使用 Markdown 代码块格式（不要用 ```sql 或 ```）
3. 直接以 SELECT、INSERT、UPDATE、DELETE 等 SQL 关键字开头
4. SQL 语句必须符合 {database_type} 语法
5. 使用提供的表和列名，确保大小写正确
6. 确保 SQL 语句是安全的，不包含危险操作（如 DROP、TRUNCATE 等，除非用户明确要求）
7. 优先使用 SELECT 查询
8. SQL 语句以分号结尾

示例格式：
SELECT * FROM table_name WHERE condition;
"""

        if schema_info:
            prompt += "\n**数据库架构信息:**\n"
            for table_name, columns in schema_info.items():
                prompt += f"\n表名: {table_name}\n"
                prompt += f"列: {', '.join(columns)}\n"

        return prompt

    def _clean_sql(self, sql: str) -> str:
        """清理 SQL 语句"""
        if not sql:
            return ''

        # 移除 Markdown 代码块标记（支持多种格式）
        sql = sql.replace('```sql', '').replace('```SQL', '')
        sql = sql.replace('```', '')

        # 移除前后空白
        sql = sql.strip()

        # 如果清理后为空，返回空字符串
        if not sql:
            return ''

        # 确保以分号结尾（但不要给空 SQL 添加分号）
        if not sql.endswith(';'):
            sql += ';'

        return sql

    def test_connection(self):
        """测试 AI API 连接"""
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }

            data = {
                "model": self.model,
                "messages": [
                    {"role": "user", "content": "test"}
                ],
                "max_tokens": 10
            }

            response = requests.post(
                self.api_url,
                headers=headers,
                json=data,
                timeout=10
            )

            if response.status_code == 200:
                return True, "API connection successful"
            else:
                error_msg = f"API error: {response.status_code}"
                try:
                    error_detail = response.json()
                    if 'error' in error_detail:
                        error_msg = f"API error: {error_detail['error']}"
                except:
                    pass
                return False, error_msg

        except requests.exceptions.Timeout:
            return False, "Connection timeout"
        except requests.exceptions.ConnectionError as e:
            return False, f"Connection error: {str(e)}"
        except Exception as e:
            return False, f"Test failed: {str(e)}"
