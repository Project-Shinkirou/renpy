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

## Locked Cargo build and Manager regression

The old Cargo CMake cache selected SDL2 and SDK 8.5.3. After fixing input
selection, verbose output exposed MSVC LNK1104 for python312_d.lib.
The SDK uses release CPython, so both modules now use /MD in Debug as well.
Only the build helper moves to CoreKit 255828e8ad56486d06a5a428d141aad2a0888ab3.
The ABI stays at e1de471b. The original 8.5.3 and new 8.6.2 SDK manifest
versions, URLs and hashes match their respective pins.

    cargo build --locked --offline --manifest-path shinki/Cargo.toml --target-dir .git/lab/target -j2 -vv

This run used a populated Cargo cache, CMAKE_BUILD_PARALLEL_LEVEL=2 and
SHINKI_EMU_WORK_ROOT pointing to a private verified download cache. The
native-shared core-build.json selected the installed Windows DLL. Manager
0.7.0 replayed 33 messages over 620 samples with 476 frames acquired.
The menu, choice, text input, save, change and load colors matched above.

For the separate AV check copy fixtures/av.rpy to game/script.rpy in a
fresh project. Generate its inputs in game/ and compile with SDK 8.6.2.

    ffmpeg -f lavfi -i testsrc2=size=640x360:rate=12:duration=2 -c:v libvpx -threads 2 -deadline realtime bars.webm
    ffmpeg -f lavfi -i sine=frequency=440:sample_rate=44100:duration=6 -threads 1 tone.wav

For capture only, set SDL_AUDIO_DRIVER=disk, SDL_AUDIO_DISK_OUTPUT_FILE
to a fresh absolute PCM path and SDL_AUDIO_DISK_TIMESCALE=1. Keep
SDL_AUDIODRIVER=dummy for older backends. Run the same headless command
without replay and with --frames 330 --capture-frame 30,60,120,150,210,270,320.
The run acquired 128 frames. Adjacent captured images differed throughout.
The 3,039,232 byte float32 stereo capture peaked at 0.08837. At 48 kHz,
250 ms FFT windows showed 440 Hz, silence and 440 Hz again across the
scripted music pause. This exercises channel pause, not OS sleep or GL loss.

## Release blockers

Static 8.6.2 builds require RENPY_STATIC_ROOT containing SDL3 headers,
lib/libSDL3.a and the matching target Python and Ren’Py archives.
The Android and iOS SDL2 recipes, offscreen patch and source notices
remain historical. Reconcile those with renpy-build e81edff3e5260a3bd505178126d1cc48aa4655f4
and check mobile symbol isolation and graphics lifecycle before release.
Linux, macOS and mobile binaries were not built. Release sequence 10 and
the existing catalog and signing inputs have not been promoted or republished.
The official Web page still requires DOM ownership and lacks the Manager
Worker query entry point. No Web core is advertised.
