use anyhow::{Context, Result, bail};
use shinki_emu_build::{
    BuildAsset, CoreBuildManifest, android_ndk, configure_cmake, generate_import_library, inputs,
    link_android_static_core, link_apple_static_core, write_core_build_manifest,
};
use std::{env, path::PathBuf};

fn asset(source: PathBuf, dest: &str) -> BuildAsset {
    BuildAsset {
        source,
        dest: dest.into(),
    }
}
fn run() -> Result<()> {
    let target = env::var("TARGET")?;
    let static_build = env::var_os("CARGO_FEATURE_STATIC").is_some();
    let android = target.ends_with("-linux-android");
    let ios = target.contains("apple-ios");
    if static_build && !(ios || android) {
        bail!("Ren'Py static embedding requires an iOS or Android target");
    }
    if ios && !static_build {
        bail!("Ren'Py iOS targets require the static adapter feature");
    }
    let builtin_runtime = static_build || android;
    let source = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").context("CARGO_MANIFEST_DIR")?);
    println!("cargo:rerun-if-changed=../scripts/generate_styles.py");
    let native_inputs = inputs::renpy(&source, &target, builtin_runtime)?;
    let runtime_root = native_inputs.static_root;
    if builtin_runtime {
        let root = runtime_root.as_ref().context("target Ren'Py runtime archives")?;
        for relative in [
            "include/python3.12/Python.h",
            "include/python3.12/pyconfig.h",
            "include/shinki-renpy-symbols.h",
            "lib/librenpy.a",
            "lib/libpython3.12.a",
            "lib/pkgconfig/shinki-renpy-runtime.pc",
        ] {
            if !root.join(relative).is_file() {
                bail!(
                    "missing target Ren'Py runtime input: {}",
                    root.join(relative).display()
                );
            }
        }
    }
    let sdk = native_inputs.sdk;
    let python = native_inputs.python;
    let sdl = native_inputs.sdl_include;
    let cython_license = native_inputs.cython_license;
    println!(
        "cargo:rerun-if-changed={}",
        source.join("core.cpp").display()
    );
    println!(
        "cargo:rerun-if-changed={}",
        source.join("CMakeLists.txt").display()
    );
    println!(
        "cargo:rerun-if-changed={}",
        source.join("shinki_renpy_bridge.py").display()
    );
    println!(
        "cargo:rerun-if-changed={}",
        source.join("shinki_save_migration.py").display()
    );
    println!(
        "cargo:rerun-if-changed={}",
        source.join("../renpy").display()
    );
    let native_dir = if target.contains("windows") {
        sdk.join("lib/py3-windows-x86_64")
    } else if target.ends_with("apple-darwin") {
        sdk.join("lib/py3-mac-universal")
    } else {
        sdk.join("lib/py3-linux-x86_64")
    };
    let python_lib = if target.contains("windows") {
        native_dir.join("libpython3.12.dll")
    } else if target.ends_with("apple-darwin") {
        native_dir.join("librenpython.dylib")
    } else {
        native_dir.join("librenpython.so")
    };
    let renpython_lib = if target.contains("windows") {
        native_dir.join("librenpython.dll")
    } else if target.ends_with("apple-darwin") {
        native_dir.join("librenpython.dylib")
    } else {
        native_dir.join("librenpython.so")
    };
    for path in [&python_lib, &renpython_lib] {
        if !builtin_runtime && !path.exists() {
            bail!("missing Ren'Py runtime library: {}", path.display());
        }
    }
    let mut definitions = vec![
        ("RENPY_SDK_ROOT".into(), sdk.to_string_lossy().into_owned()),
        (
            "RENPY_PYTHON_DEV".into(),
            python.to_string_lossy().into_owned(),
        ),
        (
            "RENPY_SDL_INCLUDE".into(),
            sdl.to_string_lossy().into_owned(),
        ),
        (
            "RENPY_CYTHON_LICENSE".into(),
            cython_license.to_string_lossy().into_owned(),
        ),
    ];
    if static_build {
        definitions.push(("RENPY_STATIC".into(), "ON".into()));
    }
    if let Some(root) = &runtime_root {
        definitions.push((
            "RENPY_STATIC_ROOT".into(),
            root.to_string_lossy().into_owned(),
        ));
    }
    if android {
        if !static_build {
            println!(
                "cargo:rerun-if-changed={}",
                source.join("android/exports.map").display()
            );
        }
        let ndk = android_ndk()?;
        let toolchain = ndk.join("build/cmake/android.toolchain.cmake");
        if !toolchain.is_file() {
            bail!("Android NDK CMake toolchain is missing: {}", toolchain.display());
        }
        let abi = match target.as_str() {
            "aarch64-linux-android" => "arm64-v8a",
            "x86_64-linux-android" => "x86_64",
            _ => bail!("unsupported Ren'Py Android target {target}"),
        };
        definitions.extend([
            ("CMAKE_TOOLCHAIN_FILE".into(), toolchain.to_string_lossy().into_owned()),
            ("ANDROID_ABI".into(), abi.into()),
            ("ANDROID_PLATFORM".into(), "android-28".into()),
            ("ANDROID_STL".into(), "c++_shared".into()),
            ("CMAKE_POSITION_INDEPENDENT_CODE".into(), "ON".into()),
        ]);
    }
    if target.contains("apple") {
        let ios = target.contains("apple-ios");
        // Each standalone core ZIP is for one target, even with a universal SDK.
        let architecture = if target.starts_with("aarch64-") {
            "arm64"
        } else {
            "x86_64"
        };
        let system = if ios { "iOS" } else { "Darwin" };
        definitions.push(("CMAKE_SYSTEM_NAME".into(), system.into()));
        definitions.push(("CMAKE_OSX_ARCHITECTURES".into(), architecture.into()));
        if ios {
            let sdk = if target.ends_with("-sim") || target.starts_with("x86_64-") {
                "iphonesimulator"
            } else {
                "iphoneos"
            };
            definitions.push(("CMAKE_OSX_SYSROOT".into(), sdk.into()));
            definitions.push(("CMAKE_OSX_DEPLOYMENT_TARGET".into(), "16.0".into()));
            definitions.push((
                "CMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED".into(),
                "NO".into(),
            ));
        }
        let toolchain =
            PathBuf::from(env::var_os("OUT_DIR").context("OUT_DIR")?).join("apple.cmake");
        std::fs::write(&toolchain, format!("set(CMAKE_SYSTEM_NAME {system})\n"))?;
        definitions.push((
            "CMAKE_TOOLCHAIN_FILE".into(),
            toolchain.to_string_lossy().into_owned(),
        ));
    }
    if target.ends_with("windows-msvc") {
        let imports = PathBuf::from(env::var_os("OUT_DIR").context("OUT_DIR")?).join("imports");
        for library in [&python_lib, &renpython_lib] {
            generate_import_library(library, &imports, &target)?;
        }
        definitions.push((
            "RENPY_IMPORT_LIBRARY_DIR".into(),
            imports.to_string_lossy().into_owned(),
        ));
    }
    definitions.push((
        "Python3_EXECUTABLE".into(),
        native_inputs.interpreter.to_string_lossy().into_owned(),
    ));
    let native_build = configure_cmake(&source, &definitions, &["install"])?;
    let install = native_build.join("install");
    let library = if static_build {
        let root = runtime_root.as_ref().context("target Ren'Py runtime archives")?;
        if ios {
            link_apple_static_core("renpy", &native_build, std::slice::from_ref(root))?
        } else {
            link_android_static_core(&native_build, std::slice::from_ref(root))?;
            install.join("lib/libshinki_emu_renpy.a")
        }
    } else if target.contains("windows") {
        install.join("shinki_emu_renpy.dll")
    } else if target.contains("apple") {
        install.join("shinki_emu_renpy.dylib")
    } else {
        install.join("shinki_emu_renpy.so")
    };
    let mut manifest = CoreBuildManifest::new(
        "renpy",
        if static_build {
            "native-static"
        } else {
            "native-shared"
        },
    )?;
    manifest.native_library = Some(library);
    manifest.resources = vec![asset(install.join("Resources"), "Resources")];
    let repo = source.parent().context("Ren'Py repository directory")?;
    let notices = repo.join("licenses/renpy");
    manifest.licenses = vec![
        asset(source.join("LICENSE"), "licenses/renpy/LICENSE-SHINKI.txt"),
        asset(
            repo.join("README.rst"),
            "licenses/renpy/MODIFICATIONS.rst",
        ),
        asset(sdk.join("LICENSE.txt"), "licenses/renpy/LICENSE-RenPy.txt"),
        asset(
            if let Some(root) = &runtime_root {
                root.join("LICENSE-CPython.txt")
            } else {
                python.join(if target.contains("windows") {
                    "LICENSE.txt"
                } else {
                    "LICENSE"
                })
            },
            "licenses/renpy/LICENSE-CPython.txt",
        ),
        asset(
            cython_license.with_file_name("COPYING.txt"),
            "licenses/renpy/COPYING-Cython.txt",
        ),
        asset(cython_license, "licenses/renpy/LICENSE-Cython.txt"),
        asset(notices.join("README.txt"), "licenses/renpy/README.txt"),
        asset(notices.join("RELINKING.md"), "licenses/renpy/RELINKING.md"),
        asset(notices.join("python"), "licenses/renpy/python"),
        asset(notices.join("python-sources.json"), "licenses/renpy/python-sources.json"),
        asset(notices.join("native-sources.json"), "licenses/renpy/native-sources.json"),
    ];
    if android && let Some(root) = &runtime_root {
        manifest.licenses.push(asset(
            root.join("LICENSE-Cubism-Headers.md"),
            "licenses/renpy/LICENSE-Cubism-Headers.md",
        ));
    }
    if !builtin_runtime {
        manifest.licenses.push(asset(
            notices.join("LICENSE-SDL3.txt"),
            "licenses/renpy/LICENSE-SDL3.txt",
        ));
        manifest.licenses.push(asset(
            notices.join("LICENSE-CPython-target.txt"),
            "licenses/renpy/LICENSE-CPython-target.txt",
        ));
    }
    if ios && let Some(root) = &runtime_root {
        manifest.licenses.push(asset(
            root.join("LICENSE-MetalANGLE.txt"),
            "licenses/renpy/LICENSE-MetalANGLE.txt",
        ));
    }
    if target.ends_with("windows-msvc") {
        manifest.licenses.push(asset(
            notices.join("LICENSE-ANGLE.txt"),
            "licenses/renpy/LICENSE-ANGLE.txt",
        ));
        manifest.licenses.push(asset(
            native_dir.join("libwinpthread-1.txt"),
            "licenses/renpy/libwinpthread-1.txt",
        ));
    }
    write_core_build_manifest(&manifest)?;
    if target.ends_with("windows-msvc") {
        println!(
            "cargo:rustc-link-search=native={}",
            install.join("lib").display()
        );
        println!("cargo:rustc-link-lib=dylib=shinki_emu_renpy");
    }
    Ok(())
}
fn main() {
    if let Err(error) = run() {
        panic!("Ren'Py native build failed: {error:#}");
    }
}
