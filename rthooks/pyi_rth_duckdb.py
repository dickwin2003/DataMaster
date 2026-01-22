"""
PyInstaller 运行时钩子 - 修复 duckdb 的 importlib.metadata 问题
在导入 duckdb 之前设置版本信息，避免 PackageNotFoundError
"""
import sys
import importlib.metadata as _metadata

# 保存原始的 distribution 函数
_original_distribution = _metadata.distribution


def _patched_distribution(distribution_name):
    """修补后的 distribution 函数，为 duckdb 提供假版本信息"""
    try:
        return _original_distribution(distribution_name)
    except _metadata.PackageNotFoundError:
        if distribution_name == "duckdb":
            # 创建一个假的 Distribution 对象
            from importlib.metadata import Distribution

            class FakeDistribution(Distribution):
                @property
                def version(self):
                    return "0.9.2"  # duckdb 版本

                def locate_file(self, path):
                    return None

            return FakeDistribution()
        raise


# 在导入 duckdb 之前打补丁
_metadata.distribution = _patched_distribution
