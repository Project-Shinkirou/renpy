"""Check the Android recipe against a checked-out renpy-build without compiling it."""

import argparse
import os
from pathlib import Path
import sys
import tempfile

import android_runtime as adapter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_root", type=Path)
    args = parser.parse_args()
    root = args.build_root.resolve()
    sys.path.insert(0, str(root))
    os.cpu_count = lambda: 2
    adapter.configure_android(Path(__file__).resolve().parent)
    from renpybuild.task import tasks, annotators
    from renpybuild.context import Context

    rows = {(t.name, t.task, t.kind) for t in tasks}
    assert ("sdl3", "unpack", "host") in rows
    assert ("sdl3", "build", "arch") in rows
    assert ("rapt", "android_module", "platform") in rows
    assert ("librenpy", "build", "arch") in rows
    assert not any((n, t) in {("rapt", "copy"), ("sdl3", "rapt"), ("pyjnius", "rapt")}
                   for n, t, _ in rows)

    with tempfile.TemporaryDirectory() as tmp:
        for target, arch in adapter.ARCHITECTURES.items():
            c = Context("android", arch, Path(tmp), argparse.Namespace(
                sdl=False, experimental=False, nostrip=False))
            c.set_names("arch", "build", "sdl3")
            for annotate in annotators:
                annotate(c)
            flags = c.get("cmake_args")
            for expected in ("-DSDL_OFFSCREEN=ON", "-DSDL_ANDROID_JAR=OFF",
                             "-DCMAKE_BUILD_PARALLEL_LEVEL=2", "android-ndk-r29/"):
                assert expected in flags, (target, flags)
            print(target, "SDL3 offscreen task configuration passed")


if __name__ == "__main__":
    main()
