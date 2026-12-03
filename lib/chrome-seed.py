"""Copy the login Chrome profile without its locks and caches."""

import shutil
import sys

SKIP = shutil.ignore_patterns(
    "Singleton*", "DevToolsActivePort", "Cache", "Code Cache", "GPUCache", "DawnCache",
    "GrShaderCache", "ShaderCache", "Crashpad", "component_crx_cache", "BrowserMetrics*")

if __name__ == "__main__":
    source, target = sys.argv[1:]
    shutil.copytree(source, target, ignore=SKIP, symlinks=True, dirs_exist_ok=True)
