"""
配置迁移脚本 - 将 JSON 配置迁移到 SQLite 数据库
"""
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.config_manager import ConfigManager


def migrate_configurations():
    """迁移所有配置到 SQLite 数据库"""
    print("=" * 60)
    print("配置迁移工具 - JSON → SQLite")
    print("=" * 60)
    print()
    
    # 初始化配置管理器
    config_manager = ConfigManager()
    
    # JSON 文件路径
    connections_json = Path(__file__).parent / "src" / "config" / "connections.json"
    ai_config_json = Path(__file__).parent / "src" / "config" / "ai_config.json"
    
    # 检查文件是否存在
    has_connections = connections_json.exists()
    has_ai_config = ai_config_json.exists()
    
    if not has_connections and not has_ai_config:
        print("⚠ 未找到 JSON 配置文件，跳过迁移")
        print()
        return
    
    print("开始迁移配置...")
    print()
    
    # 执行迁移
    config_manager.migrate_from_json(
        str(connections_json) if has_connections else None,
        str(ai_config_json) if has_ai_config else None
    )
    
    print()
    print("=" * 60)
    print("迁移完成！")
    print("=" * 60)
    print()
    
    # 显示迁移结果
    connections = config_manager.get_all_connections()
    print(f"✓ 连接配置: {len(connections)} 个")
    for name in connections.keys():
        print(f"  - {name}")
    
    print()
    
    ai_config = config_manager.get_ai_config()
    if ai_config:
        print(f"✓ AI 配置: 已迁移")
        print(f"  - API URL: {ai_config['api_url']}")
        print(f"  - Model: {ai_config['model']}")
    else:
        print("○ AI 配置: 未配置")
    
    print()
    print("数据库位置: config/metadata.db")
    print()
    
    # 询问是否删除 JSON 文件
    print("=" * 60)
    response = input("是否删除旧的 JSON 配置文件? (y/N): ").strip().lower()
    
    if response == 'y':
        if has_connections:
            connections_json.unlink()
            print(f"✓ 已删除: {connections_json}")
        
        if has_ai_config:
            ai_config_json.unlink()
            print(f"✓ 已删除: {ai_config_json}")
        
        print()
        print("✓ JSON 配置文件已清理")
    else:
        print()
        print("○ 保留 JSON 配置文件（可以手动删除）")
    
    print()


if __name__ == "__main__":
    try:
        migrate_configurations()
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
