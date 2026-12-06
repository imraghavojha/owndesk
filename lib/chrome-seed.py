"""Copy the login Chrome profile without its locks, caches and symlinks."""

import os
import shutil
import sys

NAMES = shutil.ignore_patterns(
    "Singleton*", "DevToolsActivePort", "Cache", "Code Cache", "GPUCache", "DawnCache",
    "GrShaderCache", "ShaderCache", "Crashpad", "component_crx_cache", "BrowserMetrics*")
# Components Chrome downloaded into the user data directory itself.
DOWNLOADS = {"optimization_guide_model_store", "WasmTtsEngine", "OnDeviceHeadSuggestModel"}


if __name__ == "__main__":
    source, target = sys.argv[1:]

    def skip(directory, names):
        # A copied link would keep pointing into the login profile.
        links = {name for name in names if os.path.islink(os.path.join(directory, name))}
        downloads = DOWNLOADS.intersection(names) if directory == source else set()
        return links | downloads | set(NAMES(directory, names))

    shutil.copytree(source, target, ignore=skip, dirs_exist_ok=True)
