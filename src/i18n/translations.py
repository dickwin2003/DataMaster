"""
翻译字典 - 支持中文、英文、日文
"""

TRANSLATIONS = {
    'zh_CN': {
        # 菜单栏
        'menu_file': '文件',
        'menu_connection': '连接',
        'menu_tools': '工具',
        'menu_help': '帮助',
        'menu_new_connection': '新建连接',
        'menu_edit_connection': '编辑连接',
        'menu_delete_connection': '删除连接',
        'menu_refresh': '刷新',
        'menu_import_file': '导入文件',
        'menu_export_all': '导出所有结果',
        'menu_exit': '退出',
        'menu_sql_tasks': 'SQL 任务管理',
        'menu_query_history': '查询历史',
        'menu_find_replace': '查找替换',
        'menu_about': '关于',
        
        # 左侧面板
        'left_panel_title': '数据库连接',
        'search_placeholder': '搜索连接...',
        'new_connection_tooltip': '新建连接 (Ctrl+N)',
        'refresh_tooltip': '刷新连接列表',
        'delete_tooltip': '删除选中的连接',
        
        # 连接状态
        'status_not_connected': '⚠ 未连接数据库',
        'status_connected': '✓ 已连接',
        'status_connecting': '正在连接...',
        
        # 查询标签页
        'query_window': '查询窗口',
        'new_query': '+ 新建查询',
        'common_snippets': '常用片段',
        'select_snippet': '-- 选择常用片段 --',
        'insert_btn': '插入',
        'manage_btn': '管理',
        'execute_query': '▶ 执行查询 (Ctrl+Enter)',
        'save_task': '💾 保存任务',
        'sql_query_label': 'SQL 查询（支持多条，用分号;分隔）:',
        'sql_placeholder': '-- 输入 SQL 查询，多条查询用分号分隔\n-- 提示：可以选中部分 SQL 后按 Ctrl+Enter 只执行选中的部分\n-- 示例:\nSELECT * FROM user WHERE age > 18;\nINSERT INTO user (name, age) VALUES (\'张三\', 25);\nUPDATE user SET age = 26 WHERE name = \'张三\';',
        'connection_status_not_connected': '未连接',
        
        # 结果标签页
        'result_tabs': '查询结果',
        'query_result': '查询 {0} ({1})',
        'cross_db_result': '🔄 跨库查询结果',
        'error_tab': '❌ 错误',
        'sql_execution_failed': '❌ SQL 执行失败',
        
        # 按钮和操作
        'connect': '连接',
        'disconnect': '断开连接',
        'refresh': '刷新',
        'export': '导出',
        'import': '导入',
        'delete': '删除',
        'edit': '编辑',
        'save': '保存',
        'cancel': '取消',
        'ok': '确定',
        'yes': '是',
        'no': '否',
        
        # 对话框标题
        'dialog_connection_config': '连接配置',
        'dialog_confirm': '确认',
        'dialog_warning': '警告',
        'dialog_error': '错误',
        'dialog_success': '成功',
        'dialog_info': '提示',
        
        # 消息
        'msg_connection_success': '已成功连接到 {0} 数据库: {1}',
        'msg_connection_failed': '连接失败',
        'msg_disconnected': '✓ 已断开连接 \'{0}\'',
        'msg_query_complete': '✓ 查询完成，共 {0} 个结果集，{1} 行，耗时 {2}ms',
        'msg_query_failed': '✗ 查询失败',
        'msg_no_connection': '请先连接数据库',
        'msg_no_sql': '请输入 SQL 查询',
        'msg_confirm_delete': '确定要删除连接 \'{0}\' 吗？',
        'msg_confirm_disconnect': '确定要断开连接 \'{0}\' 吗？',
        
        # 右键菜单
        'context_connect': '连接',
        'context_disconnect': '断开连接',
        'context_edit': '编辑',
        'context_delete': '删除',
        'context_refresh': '刷新',
        'context_query_data': '查询数据 (前100行)',
        'context_query_all': '查询全部数据',
        'context_view_structure': '查看表结构',
        'context_export_data': '导出数据',
        'context_copy_name': '复制表名',
        'context_drop_table': '删除表',
        'context_use_database': '使用此数据库',
        'context_database_info': '数据库信息',
        
        # 数据库对象
        'databases_list': '💾 数据库列表',
        'tables': '📊 表',
        'views': '🔍 视图',
        'functions': '⚙️ 函数',
        'procedures': '📝 存储过程',
        'loading': '加载中...',
        
        # 语言选择
        'language': '语言',
        'language_chinese': '中文',
        'language_english': 'English',
        'language_japanese': '日本語',
    },
    
    'en_US': {
        # Menu bar
        'menu_file': 'File',
        'menu_connection': 'Connection',
        'menu_tools': 'Tools',
        'menu_help': 'Help',
        'menu_new_connection': 'New Connection',
        'menu_edit_connection': 'Edit Connection',
        'menu_delete_connection': 'Delete Connection',
        'menu_refresh': 'Refresh',
        'menu_import_file': 'Import File',
        'menu_export_all': 'Export All Results',
        'menu_exit': 'Exit',
        'menu_sql_tasks': 'SQL Task Manager',
        'menu_query_history': 'Query History',
        'menu_find_replace': 'Find & Replace',
        'menu_about': 'About',
        
        # Left panel
        'left_panel_title': 'Database Connections',
        'search_placeholder': 'Search connections...',
        'new_connection_tooltip': 'New Connection (Ctrl+N)',
        'refresh_tooltip': 'Refresh connection list',
        'delete_tooltip': 'Delete selected connection',
        
        # Connection status
        'status_not_connected': '⚠ Not connected to database',
        'status_connected': '✓ Connected',
        'status_connecting': 'Connecting...',
        
        # Query tab
        'query_window': 'Query Window',
        'new_query': '+ New Query',
        'common_snippets': 'Common Snippets',
        'select_snippet': '-- Select a snippet --',
        'insert_btn': 'Insert',
        'manage_btn': 'Manage',
        'execute_query': '▶ Execute Query (Ctrl+Enter)',
        'save_task': '💾 Save Task',
        'sql_query_label': 'SQL Query (multiple queries separated by semicolon):',
        'sql_placeholder': '-- Enter SQL query, separate multiple queries with semicolon\n-- Tip: Select part of SQL and press Ctrl+Enter to execute only selected part\n-- Example:\nSELECT * FROM user WHERE age > 18;\nINSERT INTO user (name, age) VALUES (\'John\', 25);\nUPDATE user SET age = 26 WHERE name = \'John\';',
        'connection_status_not_connected': 'Not connected',
        
        # Result tabs
        'result_tabs': 'Query Results',
        'query_result': 'Query {0} ({1})',
        'cross_db_result': '🔄 Cross-DB Query Result',
        'error_tab': '❌ Error',
        'sql_execution_failed': '❌ SQL Execution Failed',
        
        # Buttons and actions
        'connect': 'Connect',
        'disconnect': 'Disconnect',
        'refresh': 'Refresh',
        'export': 'Export',
        'import': 'Import',
        'delete': 'Delete',
        'edit': 'Edit',
        'save': 'Save',
        'cancel': 'Cancel',
        'ok': 'OK',
        'yes': 'Yes',
        'no': 'No',
        
        # Dialog titles
        'dialog_connection_config': 'Connection Configuration',
        'dialog_confirm': 'Confirm',
        'dialog_warning': 'Warning',
        'dialog_error': 'Error',
        'dialog_success': 'Success',
        'dialog_info': 'Information',
        
        # Messages
        'msg_connection_success': 'Successfully connected to {0} database: {1}',
        'msg_connection_failed': 'Connection failed',
        'msg_disconnected': '✓ Disconnected \'{0}\'',
        'msg_query_complete': '✓ Query completed, {0} result sets, {1} rows, {2}ms',
        'msg_query_failed': '✗ Query failed',
        'msg_no_connection': 'Please connect to database first',
        'msg_no_sql': 'Please enter SQL query',
        'msg_confirm_delete': 'Are you sure to delete connection \'{0}\'?',
        'msg_confirm_disconnect': 'Are you sure to disconnect \'{0}\'?',
        
        # Context menu
        'context_connect': 'Connect',
        'context_disconnect': 'Disconnect',
        'context_edit': 'Edit',
        'context_delete': 'Delete',
        'context_refresh': 'Refresh',
        'context_query_data': 'Query Data (First 100 rows)',
        'context_query_all': 'Query All Data',
        'context_view_structure': 'View Table Structure',
        'context_export_data': 'Export Data',
        'context_copy_name': 'Copy Table Name',
        'context_drop_table': 'Drop Table',
        'context_use_database': 'Use This Database',
        'context_database_info': 'Database Info',
        
        # Database objects
        'databases_list': '💾 Databases',
        'tables': '📊 Tables',
        'views': '🔍 Views',
        'functions': '⚙️ Functions',
        'procedures': '📝 Procedures',
        'loading': 'Loading...',
        
        # Language selection
        'language': 'Language',
        'language_chinese': '中文',
        'language_english': 'English',
        'language_japanese': '日本語',
    },
    
    'ja_JP': {
        # メニューバー
        'menu_file': 'ファイル',
        'menu_connection': '接続',
        'menu_tools': 'ツール',
        'menu_help': 'ヘルプ',
        'menu_new_connection': '新規接続',
        'menu_edit_connection': '接続を編集',
        'menu_delete_connection': '接続を削除',
        'menu_refresh': '更新',
        'menu_import_file': 'ファイルをインポート',
        'menu_export_all': 'すべての結果をエクスポート',
        'menu_exit': '終了',
        'menu_sql_tasks': 'SQLタスク管理',
        'menu_query_history': 'クエリ履歴',
        'menu_find_replace': '検索と置換',
        'menu_about': 'について',
        
        # 左パネル
        'left_panel_title': 'データベース接続',
        'search_placeholder': '接続を検索...',
        'new_connection_tooltip': '新規接続 (Ctrl+N)',
        'refresh_tooltip': '接続リストを更新',
        'delete_tooltip': '選択した接続を削除',
        
        # 接続状態
        'status_not_connected': '⚠ データベースに接続されていません',
        'status_connected': '✓ 接続済み',
        'status_connecting': '接続中...',
        
        # クエリタブ
        'query_window': 'クエリウィンドウ',
        'new_query': '+ 新規クエリ',
        'common_snippets': 'よく使うスニペット',
        'select_snippet': '-- スニペットを選択 --',
        'insert_btn': '挿入',
        'manage_btn': '管理',
        'execute_query': '▶ クエリを実行 (Ctrl+Enter)',
        'save_task': '💾 タスクを保存',
        'sql_query_label': 'SQLクエリ（複数のクエリはセミコロンで区切る）:',
        'sql_placeholder': '-- SQLクエリを入力、複数のクエリはセミコロンで区切る\n-- ヒント：SQLの一部を選択してCtrl+Enterを押すと、選択した部分のみ実行されます\n-- 例:\nSELECT * FROM user WHERE age > 18;\nINSERT INTO user (name, age) VALUES (\'太郎\', 25);\nUPDATE user SET age = 26 WHERE name = \'太郎\';',
        'connection_status_not_connected': '未接続',
        
        # 結果タブ
        'result_tabs': 'クエリ結果',
        'query_result': 'クエリ {0} ({1})',
        'cross_db_result': '🔄 クロスDBクエリ結果',
        'error_tab': '❌ エラー',
        'sql_execution_failed': '❌ SQL実行失敗',
        
        # ボタンとアクション
        'connect': '接続',
        'disconnect': '切断',
        'refresh': '更新',
        'export': 'エクスポート',
        'import': 'インポート',
        'delete': '削除',
        'edit': '編集',
        'save': '保存',
        'cancel': 'キャンセル',
        'ok': 'OK',
        'yes': 'はい',
        'no': 'いいえ',
        
        # ダイアログタイトル
        'dialog_connection_config': '接続設定',
        'dialog_confirm': '確認',
        'dialog_warning': '警告',
        'dialog_error': 'エラー',
        'dialog_success': '成功',
        'dialog_info': '情報',
        
        # メッセージ
        'msg_connection_success': '{0}データベースに正常に接続しました: {1}',
        'msg_connection_failed': '接続に失敗しました',
        'msg_disconnected': '✓ \'{0}\'を切断しました',
        'msg_query_complete': '✓ クエリ完了、{0}件の結果セット、{1}行、{2}ms',
        'msg_query_failed': '✗ クエリに失敗しました',
        'msg_no_connection': '最初にデータベースに接続してください',
        'msg_no_sql': 'SQLクエリを入力してください',
        'msg_confirm_delete': '接続\'{0}\'を削除してもよろしいですか？',
        'msg_confirm_disconnect': '接続\'{0}\'を切断してもよろしいですか？',
        
        # コンテキストメニュー
        'context_connect': '接続',
        'context_disconnect': '切断',
        'context_edit': '編集',
        'context_delete': '削除',
        'context_refresh': '更新',
        'context_query_data': 'データをクエリ（最初の100行）',
        'context_query_all': 'すべてのデータをクエリ',
        'context_view_structure': 'テーブル構造を表示',
        'context_export_data': 'データをエクスポート',
        'context_copy_name': 'テーブル名をコピー',
        'context_drop_table': 'テーブルを削除',
        'context_use_database': 'このデータベースを使用',
        'context_database_info': 'データベース情報',
        
        # データベースオブジェクト
        'databases_list': '💾 データベース一覧',
        'tables': '📊 テーブル',
        'views': '🔍 ビュー',
        'functions': '⚙️ 関数',
        'procedures': '📝 ストアドプロシージャ',
        'loading': '読み込み中...',
        
        # 言語選択
        'language': '言語',
        'language_chinese': '中文',
        'language_english': 'English',
        'language_japanese': '日本語',
    }
}
