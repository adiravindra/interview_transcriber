"""Configure NVIDIA wheel DLL directories for Windows GPU inference."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys


_DLL_HANDLES: list[object] = []
_RUNTIME_PACKAGES = {
    "nvidia.cublas": "nvidia-cublas-cu12",
    "nvidia.cuda_nvrtc": "nvidia-cuda-nvrtc-cu12",
    "nvidia.cudnn": "nvidia-cudnn-cu12",
}


def configure_windows_cuda_runtime(
    *,
    platform_name: str | None = None,
    find_spec=None,
    add_dll_directory=None,
    environ=None,
    handle_store: list[object] | None = None,
) -> tuple[Path, ...]:
    """Expose project-local CUDA 12 and cuDNN 9 wheel DLLs to CTranslate2."""
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name != "win32":
        return ()

    find_spec = importlib.util.find_spec if find_spec is None else find_spec
    add_dll_directory = (
        os.add_dll_directory if add_dll_directory is None else add_dll_directory
    )
    environ = os.environ if environ is None else environ
    handle_store = _DLL_HANDLES if handle_store is None else handle_store
    if handle_store:
        return ()

    directories: list[Path] = []
    for module_name, distribution_name in _RUNTIME_PACKAGES.items():
        spec = find_spec(module_name)
        locations = None if spec is None else spec.submodule_search_locations
        if not locations:
            raise RuntimeError(
                "CUDA GPU inference requires the Windows package "
                f"{distribution_name}"
            )
        package_directory = Path(next(iter(locations)))
        binary_directory = package_directory / "bin"
        if not binary_directory.is_dir():
            raise RuntimeError(
                f"CUDA runtime directory is missing for {distribution_name}: "
                f"{binary_directory}"
            )
        directories.append(binary_directory)

    existing_path = environ.get("PATH", "")
    configured_prefix = os.pathsep.join(str(path) for path in directories)
    environ["PATH"] = (
        configured_prefix
        if not existing_path
        else configured_prefix + os.pathsep + existing_path
    )
    for directory in directories:
        handle_store.append(add_dll_directory(str(directory)))
    return tuple(directories)
