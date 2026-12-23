# Ren’Py 8.6.2 integration, 2026-12-23

The merge starts at producer a4129b244ee4f189df2d8330d102c4b0289c6ade.
The official base moves from 39895c1e017f0b36ffea2447d97eccd69d76ee1c
to b31387f3cdc2f642d65e4ecedbea2f47587d90cc (8.6.2.26112614).
The symmetric difference after patch equivalence was 59 producer commits
and 1466 upstream commits. The only differences under renpy/ against the
new tag are __init__.py, bootstrap.py, main.py and pygame/display.pyx.

## Windows x86-64 local check

Built the existing shared CMake targets in Release with MSVC 19.52, CPython
3.12.7 headers, Cython 3.2.4, SDL 3.4.18 headers and the official SDK in
sdk.json. Generated import libraries from the SDK DLL exports. Used a clean
CMake install. The upstream style generator produces the same stylesets.py
as the SDK after newline normalization. No replacement VM or renderer.

Compile a private copy of fixtures/smoke with the matching SDK first.
The Manager probe needs the compiled script. Set SDL_AUDIO_DRIVER=dummy
and SDL_AUDIODRIVER=dummy for the game and compilation. Manager 0.7.0
rejects --audio-device nullaudiodevice for this core, which owns its audio.
The native SDL dummy backend preserves timing. The fixture plays silence
and the test does not measure PCM or physical output.

    shinki-emu-manager headless --core <install>/shinki_emu_renpy.dll --game-dir <compiled-copy> --output <fresh-dir> --script shinki/fixtures/replay.json --frames 620 --capture-frame 50,120,190,260,330,420,510,610

Observed native C ABI v4, 620 samples, 789 acquired frames and 33 consumed
messages. Pixel (5,5) followed #172a4d menu, #3b2554 choice, #174b5b input,
#195b38 after entering Shinki Ω, #195b38 after save, #852b36 after change,
and #195b38 after load. The four Python save migration tests passed.
These are synthetic checks. No commercial save, video, suspend/resume,
context-loss, performance or cross-version game validation was performed.

## Release blockers

Cargo --locked -j2 failed in the CMake stage without a specific diagnostic.
CoreKit e1de471b inputs::renpy still selects renpy-sdk 8.5.3 and host sdl2.
Version the SDK input and provide SDL3 include/SDL3 plus matching static
archives before packaging. CMake now rejects a different SDK version.
The Android and iOS SDL2 recipes, offscreen patch and source notices
remain historical. Reconcile those with renpy-build e81edff3e5260a3bd505178126d1cc48aa4655f4
and check mobile symbol isolation and graphics lifecycle before release.
Linux, macOS and mobile binaries were not built. Release sequence 10 and
the existing catalog and signing inputs have not been promoted or republished.
The official Web page still requires DOM ownership and lacks the Manager
Worker query entry point. No Web core is advertised.
