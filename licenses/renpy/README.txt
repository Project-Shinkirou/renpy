Ren'Py SDK runtime in ShinkiEMU

This core contains free software, including components under the GNU Lesser General Public License version 2.1 or later. The combined librenpython.dll incorporates LGPL components, including FFmpeg and FriBidi; an outer DLL boundary does not turn those components into permissively licensed software. The copied Python library includes chardet (LGPL) and certifi (MPL-2.0).

Keep LICENSE-RenPy.txt and the component notices in this directory, including python/chardet/LICENSE and python/certifi/LICENSE. Font licenses remain beside the fonts in Resources/renpy/common. See https://www.renpy.org/doc/html/license.html for the upstream component inventory.

Before distributing a binary, provide its exact corresponding sources and tested relinking instructions. Record the locked product and Ren'Py adapter commits, Cargo.lock, toolchain, build configuration, and pinned archives. Include renpy-build@7bfab40c1174f622f644b24669afd5fb167fbb79 with the matching FFmpeg 4.3.1 and FriBidi 1.0.7 sources, patches and link recipes. native-sources.json, python-sources.json and shinki/sdk.json in the locked adapter identify additional inputs, including the chardet and certifi source archive versions and checksums.

You may modify the LGPL components and rebuild/relink the combined runtime. You may replace compatible runtime libraries and reverse-engineer the work for debugging those modifications. ShinkiEMU imposes no contractual restriction on those rights. Retain ABI-compatible libpython3.12.dll and librenpython.dll exports when replacing the runtime. The source bundle's instructions explain the combined DLL boundary and the separately rebuilt display override.

For standalone Android, the adapter DSO contains target CPython 3.12.8, the Ren'Py builtins, SDL2 and its private native dependencies. Build modified LGPL components using the corresponding sources and pinned recipes, relink the adapter with that ABI's archives via RENPY_STATIC_ROOT, then repackage the replacement DSO. The static Manager build instead requires relinking Manager. Cubism Core is not distributed; games may supply it separately.

SDK: Ren'Py 8.5.3.26051504, SHA256 ff57648f9c04f27e381c48af6d8e3ee3cdec296bed4d3831f47f09b0a71b505e. SDK Ren'Py source revision: 39895c1e017f0b36ffea2447d97eccd69d76ee1c. ShinkiEMU modifies the native adapter, host bridge and display override; use the exact adapter revision in the product's locked source references.
