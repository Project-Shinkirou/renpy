define config.name = "Shinki AV probe"
define config.screen_width = 640
define config.screen_height = 360
define config.save_directory = "shinki-synthetic-av"
define config.has_autosave = False
label main_menu:
    return
label start:
    scene expression Solid("#191919")
    show expression Movie(play="bars.webm", loop=True) as clip
    play music "tone.wav" loop
    $ renpy.pause(1.5, hard=True)
    $ renpy.music.set_pause(True)
    $ renpy.pause(1.5, hard=True)
    $ renpy.music.set_pause(False)
    $ renpy.pause(30, hard=True)
    return
