"""Copy the login Chrome profile without its locks, caches and symlinks."""

import os
import shutil
import sys

NAMES = shutil.ignore_patterns(
    "Singleton*", "DevToolsActivePort", "Cache", "Code Cache", "GPUCache", "DawnCache",
    "DawnGraphiteCache", "DawnWebGPUCache", "GraphiteDawnCache", "GrShaderCache", "ShaderCache",
    "Crashpad", "component_crx_cache", "BrowserMetrics*")
# Components Chrome downloaded into the user data directory itself.
DOWNLOADS = {"optimization_guide_model_store", "WasmTtsEngine", "OnDeviceHeadSuggestModel"}


if __name__ == "__main__":
    source, target = sys.argv[1:]
    # copytree follows a symlink at its root before invoking the ignore callback.
    if os.path.islink(source) or os.path.islink(os.path.dirname(source)):
        sys.exit("Refusing to seed from a linked login profile.")

    # The service lock covers managed starts. Also fail closed if a local
    # Chrome owner remains after the unit went inactive.
    lock = os.path.join(source, "SingletonLock")
    if os.path.islink(lock):
        host, _, pid = os.readlink(lock).rpartition("-")
        if host == os.uname().nodename and pid.isdecimal() and os.path.exists("/proc/" + pid):
            sys.exit("The login profile still has a local owner.")

    def skip(directory, names):
        # A copied link would keep pointing into the login profile.
        links = {name for name in names if os.path.islink(os.path.join(directory, name))}
        downloads = DOWNLOADS.intersection(names) if directory == source else set()
        return links | downloads | set(NAMES(directory, names))

    shutil.copytree(source, target, ignore=skip, dirs_exist_ok=True)
