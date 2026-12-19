#!/usr/bin/env python3
"""Build the fork's native ShinkiEMU adapter and capture its Cargo receipt."""

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUST = "1.99.1"
NDK = "30.0.16248370"
PLUGIN = "renpy"
TARGETS = {
    "x86_64-pc-windows-msvc": "Windows",
    "x86_64-unknown-linux-gnu": "Linux",
    "aarch64-apple-darwin": "Darwin",
    "x86_64-apple-darwin": "Darwin",
    "aarch64-linux-android": "Linux",
    "x86_64-linux-android": "Linux",
}
LINUX_PACKAGES = "build-essential cmake ninja-build pkg-config libssl-dev libbz2-dev liblzma-dev libffi-dev libsqlite3-dev libreadline-dev libexpat1-dev zlib1g-dev libasound2t64 libpulse0 libusb-1.0-0 libgl1 libxinerama1 libxcursor1"
ANDROID_PACKAGES = "build-essential cmake ninja-build pkg-config nasm yasm ccache clang-18 llvm-18 lld-18 autoconf autoconf-archive automake libtool-bin python3-jinja2 patch unzip zip bc libssl-dev libbz2-dev liblzma-dev libffi-dev libsqlite3-dev libreadline-dev libexpat1-dev zlib1g-dev libavcodec-dev libavformat-dev libswresample-dev libswscale-dev libfreetype6-dev libfribidi-dev libsdl2-dev libsdl2-image-dev libsdl2-gfx-dev libsdl2-mixer-dev libsdl2-ttf-dev libjpeg-dev libharfbuzz-dev libassimp-dev"
APPLE_PACKAGES = "ninja pkgconf"



def run(args, *, env=None, stdout=None):
    return subprocess.run(args, cwd=ROOT, env=env, stdout=stdout, check=True)


def persist(name, value):
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as stream:
            stream.write(f"{name}={value}\n")


def windows_environment(env):
    # The staging workflow also needs the compiler's exact redist directory.
    if not all(env.get(key) for key in ("VCTOOLSINSTALLDIR", "VCTOOLSREDISTDIR", "INCLUDE", "LIB")):
        vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        install = subprocess.check_output([
            vswhere, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property", "installationPath",
        ], encoding="utf-8").strip()
        if not install:
            raise RuntimeError("MSVC x64 build tools not found")
        script = Path(install) / "Common7/Tools/VsDevCmd.bat"
        output = subprocess.check_output(
            f'cmd.exe /d /u /s /c "call "{script}" -no_logo -arch=x64 -host_arch=x64 >nul && set"',
            cwd=ROOT, encoding="utf-16-le",
        )
        for line in output.splitlines():
            key, separator, value = line.partition("=")
            if key and separator:
                env[key.upper()] = value
    redist = env.get("VCTOOLSREDISTDIR")
    if not redist or not (Path(redist) / "x64").is_dir():
        raise RuntimeError("MSVC x64 redistributables are missing")
    persist("VCToolsRedistDir", redist)


def setup_android(target, env, ci):
    sdk = env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT")
    ndk = env.get("ANDROID_NDK_HOME") or env.get("ANDROID_NDK_ROOT")
    if ci:
        if not sdk:
            raise RuntimeError("Android SDK root is not configured on the runner")
        sdk = Path(sdk)
        sdkmanager = sdk / "cmdline-tools/latest/bin/sdkmanager"
        with subprocess.Popen(["yes"], stdout=subprocess.PIPE) as yes:
            try:
                subprocess.run([sdkmanager, f"--sdk_root={sdk}", "--licenses"], stdin=yes.stdout, check=True)
            finally:
                yes.terminate()
        run([sdkmanager, f"--sdk_root={sdk}", "--channel=0", f"ndk;{NDK}"])
        ndk = sdk / "ndk" / NDK
    elif not ndk and sdk:
        ndk = Path(sdk) / "ndk" / NDK
    if not ndk:
        raise RuntimeError(f"set ANDROID_NDK_HOME to NDK {NDK}")
    ndk = Path(ndk).resolve()
    properties = dict(line.split("=", 1) for line in (ndk / "source.properties").read_text().splitlines() if "=" in line)
    if next((v.strip() for k, v in properties.items() if k.strip() == "Pkg.Revision"), None) != NDK:
        raise RuntimeError(f"expected NDK {NDK} at {ndk}")
    compiler = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin"
    env["ANDROID_NDK_HOME"] = str(ndk)
    env[f"CARGO_TARGET_{target.upper().replace('-', '_')}_LINKER"] = str(compiler / f"{target}28-clang")
    persist("ANDROID_NDK_HOME", ndk)
    return compiler


def prepare(target, mode, out):
    env = os.environ.copy()
    env["RUSTUP_TOOLCHAIN"] = RUST
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    work = Path(env["RUNNER_TEMP"]).resolve() / "shinki-native" if "RUNNER_TEMP" in env else out
    env.setdefault("CARGO_TARGET_DIR", str(work / "target"))
    env.setdefault("SHINKI_EMU_WORK_ROOT", str(work / target))
    persist("RUSTUP_TOOLCHAIN", RUST)
    ci = env.get("GITHUB_ACTIONS") == "true"
    android = target.endswith("-linux-android")
    host = platform.system()
    if android and (host != "Linux" or platform.machine() != "x86_64"):
        raise RuntimeError("the standalone Android recipe uses a Linux x86_64 host")
    if not android and not TARGETS[target] == host:
        raise RuntimeError(f"{target} requires a {TARGETS[target]} host")
    machine = platform.machine()
    cross_macos = host == "Darwin" and machine == "x86_64" and target == "aarch64-apple-darwin"
    if not android and mode == "standalone" and not cross_macos:
        architecture = {"AMD64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
        if not target.startswith(architecture + "-"):
            raise RuntimeError(f"{target} requires a native {target.split('-')[0]} runner")
    if host == "Windows":
        windows_environment(env)
    # Use the SDK's FFmpeg. An ambient product-wide install would add a second ABI.
    env.pop("SHINKI_EMU_FFMPEG_INSTALLED", None)
    if ci and host == "Linux":
        run(["sudo", "apt-get", "update"])
        run(["sudo", "apt-get", "install", "-y", "--no-install-recommends", *(ANDROID_PACKAGES if android else LINUX_PACKAGES).split()])
        if android:
            # renpy-build imports the Jinja2 installed for Ubuntu's Python.
            tools = out / "host-tools"
            tools.mkdir()
            (tools / "python3").symlink_to("/usr/bin/python3")
            env["PATH"] = str(tools) + os.pathsep + env["PATH"]
    if ci and host == "Darwin":
        run(["brew", "install", *APPLE_PACKAGES.split()])
    # rustup itself must be able to run before the selected toolchain exists.
    run(["rustup", "toolchain", "install", RUST, "--profile", "minimal", "--no-self-update"])
    run(["rustup", "target", "add", "--toolchain", RUST, target], env=env)
    return env, setup_android(target, env, ci) if android else None, cross_macos


def cargo_report(path, target, mode):
    reports = []
    dylibs = []
    runtime = set()
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            message = json.loads(line)
            reason = message["reason"]
            if reason == "build-script-executed":
                directory = Path(message["out_dir"])
                native = directory / "native-inputs.json"
                if native.is_file():
                    runtime.update(Path(p).parent for p in json.loads(native.read_text(encoding="utf-8"))["runtime"])
                report = directory / "core-build.json"
                if report.is_file():
                    data = json.loads(report.read_text(encoding="utf-8"))
                    if data["plugin_id"] == PLUGIN:
                        reports.append(data)
            elif reason == "compiler-artifact" and "cdylib" in message["target"]["crate_types"]:
                dylibs.extend(Path(p) for p in message["filenames"] if p.endswith(".dylib"))
    report, = reports
    artifact_kind = "native-static" if mode == "signed-input" else "native-shared"
    if report["target"] != target or report["artifact_kind"] != artifact_kind:
        raise RuntimeError(f"wrong core-build.json target or artifact kind: {report}")
    library = Path(report["native_library"])
    if not library.is_absolute() or not library.is_file():
        raise RuntimeError(f"core-build.json native library is missing: {library}")
    if mode == "signed-input":
        library, = dylibs
    return library, runtime


def test_android(compiler, target, library):
    output = subprocess.check_output([
        compiler / "llvm-readelf", "-W", "-h", "-l", "--dyn-syms", library,
    ], text=True)
    machine = "AArch64" if target.startswith("aarch64-") else "X86-64"
    if not any(line.strip().startswith("Machine:") and machine.lower() in line.lower() for line in output.splitlines()):
        raise RuntimeError(f"wrong Android ELF machine: {library}")
    loads = [line.split() for line in output.splitlines() if line.lstrip().startswith("LOAD ")]
    if not loads or any(int(line[-1], 16) < 16384 for line in loads):
        raise RuntimeError(f"expected 16 KiB Android ELF LOAD alignment: {library}")
    if not any(line.endswith(" shinki_emu_query") and " GLOBAL " in line and " UND " not in line for line in output.splitlines()):
        raise RuntimeError(f"missing Android ABI query export: {library}")


def check_cross_macos(library, env):
    architecture = subprocess.check_output(["xcrun", "lipo", "-archs", library], env=env, text=True)
    if architecture.split() != ["arm64"]:
        raise RuntimeError(f"expected a thin arm64 Mach-O image: {library}")
    exports = subprocess.check_output(["xcrun", "nm", "-gUj", library], env=env, text=True)
    if "_shinki_emu_query" not in exports.splitlines():
        raise RuntimeError(f"missing macOS ARM64 ABI query export: {library}")
    print("Intel host cross-build: checked ARM64 Mach-O and ABI export; no ARM64 code executed")


def desktop_test(library, runtime, env):
    directories = [library.parent, *sorted(runtime)]
    key = {"Windows": "PATH", "Linux": "LD_LIBRARY_PATH", "Darwin": "DYLD_LIBRARY_PATH"}[platform.system()]
    test_env = env | {key: os.pathsep.join([*(str(p) for p in directories), *([env[key]] if env.get(key) else [])])}
    # Start Python with loader search roots in the environment before dlopen.
    run([sys.executable, "-B", __file__, "--probe", library, *directories], env=test_env)
    return test_env


def probe(library, directories):
    import ctypes

    # Win32's secure dependency resolver ignores PATH for ctypes.LoadLibrary.
    dll_dirs = [os.add_dll_directory(directory) for directory in directories] if os.name == "nt" else []
    try:
        query = ctypes.CDLL(library).shinki_emu_query
        query.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32))]
        query.restype = ctypes.c_int32
        api = ctypes.POINTER(ctypes.c_uint32)()
        if (query(4, ctypes.byref(api)) != 0 or not api
                or ctypes.addressof(api.contents) % ctypes.alignment(ctypes.c_uint64)
                or api[0] < 16 + 7 * ctypes.sizeof(ctypes.c_void_p) or api[1] != 4
                or ctypes.cast(api, ctypes.POINTER(ctypes.c_uint64))[1] != 6001129280376143873):
            raise RuntimeError(f"ABI v4 query failed: {library}")
        if query(3, ctypes.byref(api)) != 1 or api:
            raise RuntimeError(f"unsupported ABI version was not rejected: {library}")
    finally:
        for directory in dll_dirs:
            directory.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--mode", choices=("standalone", "signed-input"), required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    target = args.target
    expected_mode = "signed-input" if "-apple-ios" in target else "standalone"
    if args.mode != expected_mode:
        parser.error(f"{target} requires --mode {expected_mode}")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env, compiler, cross_macos = prepare(target, args.mode, out)
    command = ["cargo", "build", "--locked", "--release", "--lib", "--target", target,
               "--manifest-path", "shinki/Cargo.toml", "-p", f"shinki-emu-{PLUGIN}"]
    command.append("--message-format=json")
    run([sys.executable, "-B", "shinki/test_save_migration.py"], env=env)
    temporary = out / "cargo.jsonl.tmp"
    try:
        with temporary.open("xb") as stream:
            run(command, env=env, stdout=stream)
    except subprocess.CalledProcessError:
        # Cargo JSON contains rustc and build script diagnostics on a failed build.
        sys.stderr.write(temporary.read_text(encoding="utf-8"))
        raise
    library, runtime = cargo_report(temporary, target, args.mode)
    if compiler:
        test_android(compiler, target, library)
    elif cross_macos:
        check_cross_macos(library, env)
    else:
        desktop_test(library, runtime, env)
    temporary.rename(out / "cargo.jsonl")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--probe"]:
        probe(sys.argv[2], sys.argv[3:])
    else:
        main()
