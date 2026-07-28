import tempfile
import unittest
from pathlib import Path

from cuda_runtime import configure_windows_cuda_runtime


class FakeSpec:
    def __init__(self, package_path):
        self.submodule_search_locations = (str(package_path),)


class CudaRuntimeTests(unittest.TestCase):
    def test_configures_all_official_nvidia_wheel_directories_once(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            packages = {}
            for name in ("nvidia.cublas", "nvidia.cuda_nvrtc", "nvidia.cudnn"):
                package = root / name.replace(".", "_")
                (package / "bin").mkdir(parents=True)
                packages[name] = package

            added = []
            handles = []
            environment = {"PATH": "existing"}

            directories = configure_windows_cuda_runtime(
                platform_name="win32",
                find_spec=lambda name: FakeSpec(packages[name]),
                add_dll_directory=lambda path: added.append(path) or object(),
                environ=environment,
                handle_store=handles,
            )

            expected = tuple(packages[name] / "bin" for name in packages)
            self.assertEqual(directories, expected)
            self.assertEqual(added, [str(path) for path in expected])
            self.assertEqual(len(handles), 3)
            self.assertTrue(environment["PATH"].startswith(";".join(map(str, expected))))

            configure_windows_cuda_runtime(
                platform_name="win32",
                find_spec=lambda _name: self.fail("must use cached handles"),
                add_dll_directory=lambda _path: self.fail("must use cached handles"),
                environ=environment,
                handle_store=handles,
            )
            self.assertEqual(len(handles), 3)

    def test_fails_clearly_when_an_official_runtime_package_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder)
            (package / "bin").mkdir()

            def find_spec(name):
                return None if name == "nvidia.cudnn" else FakeSpec(package)

            with self.assertRaisesRegex(RuntimeError, "nvidia-cudnn-cu12"):
                configure_windows_cuda_runtime(
                    platform_name="win32",
                    find_spec=find_spec,
                    add_dll_directory=lambda _path: object(),
                    environ={"PATH": ""},
                    handle_store=[],
                )

    def test_is_a_noop_outside_windows(self):
        directories = configure_windows_cuda_runtime(
            platform_name="linux",
            find_spec=lambda _name: self.fail("must not inspect packages"),
            add_dll_directory=lambda _path: self.fail("must not add directories"),
            environ={"PATH": "existing"},
            handle_store=[],
        )

        self.assertEqual(directories, ())


if __name__ == "__main__":
    unittest.main()
