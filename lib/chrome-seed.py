"""Copy the login Chrome profile without its locks, caches and symlinks."""

import os
import shutil
import sys

NAMES = shutil.ignore_patterns(
    "Singleton*", "DevToolsActivePort", "Cache", "Code Cache", "GPUCache", "DawnCache",
    "GrShaderCache", "ShaderCache", "Crashpad", "component_crx_cache", "BrowserMetrics*",
    "optimization_guide_model_store", "WasmTtsEngine", "OnDeviceHeadSuggestModel")


def skip(directory, names):
    # A copied link would keep pointing into the login profile.
    links = {name for name in names if os.path.islink(os.path.join(directory, name))}
    return links | set(NAMES(directory, names))


if __name__ == "__main__":
    source, target = sys.argv[1:]
    shutil.copytree(source, target, ignore=skip, dirs_exist_ok=True)
