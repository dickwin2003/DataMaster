"""
PyInstaller runtime hook for DuckDB
Fixes importlib.metadata.version() call in DuckDB
"""
import sys
import importlib.metadata as _metadata

# Save the original version function
_original_version = _metadata.version

def _patched_version(distribution_name):
    """Patched version function that returns fallback for duckdb"""
    try:
        return _original_version(distribution_name)
    except Exception:
        # Return a fallback version for duckdb
        if distribution_name.lower() == 'duckdb':
            return '0.9.0'  # Fallback version
        raise

# Monkey patch the version function
_metadata.version = _patched_version
