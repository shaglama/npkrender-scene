"""What the renderer on the GPU is tested with: Mesa's lavapipe, a Vulkan device on the CPU, and Khronos' validation layer, which listens."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import suite

VULKAN = suite.ROOT.parent / "npkvulkan"


def lavapipe() -> str:
    """The manifest of Mesa's CPU device, which has another name on every system."""
    for folder in "/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d", "/usr/local/share/vulkan/icd.d":
        for path in sorted(Path(folder).glob("lvp_icd*.json")):
            return str(path)
    sys.exit("no lavapipe (package mesa-vulkan-drivers)")


def layer_folder() -> Path:
    for folder in suite.CACHE / "layer", Path("/usr/share/vulkan/explicit_layer.d"):
        if (folder / "VkLayer_khronos_validation.json").exists():
            return folder
    sys.exit("no VK_LAYER_KHRONOS_validation (package vulkan-validationlayers, or python3 tests/suite.py --references)")


def build_driver() -> Path:
    env = os.environ | {"NPKVULKAN_BUILD_DIR": str(suite.CACHE / "driver")}
    done = subprocess.run([VULKAN / "scripts/build_driver.sh"], stdout=subprocess.PIPE, text=True, env=env)
    if done.returncode:
        sys.exit(done.stdout)
    return Path(done.stdout.split()[-1])


def environment(validation: bool = True, **more: str) -> str:
    """Lines for the driver's environment"""
    env = {"VK_DRIVER_FILES": lavapipe(), "LP_NUM_THREADS": "2", "VK_LOADER_LAYERS_DISABLE": "~implicit~"}
    if validation:
        env |= {"VK_INSTANCE_LAYERS": "VK_LAYER_KHRONOS_validation", "VK_LAYER_PATH": str(layer_folder())}
    return "\n".join(f"{k}={v}" for k, v in (env | more).items())
