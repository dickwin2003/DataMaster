"""
PyInstaller runtime hook for DuckDB and OpenSSL
Fixes importlib.metadata.version() call in DuckDB
Fixes OpenSSL 3.0 legacy provider issue
"""
import sys
import os
import importlib.metadata as _metadata

# Fix OpenSSL 3.0 legacy provider issue for cryptography
# Set this before importing cryptography
os.environ['CRYPTOGRAPHY_OPENSSL_NO_LEGACY'] = '1'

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
