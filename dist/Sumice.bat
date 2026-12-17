@echo off
rem Spusti demo Sumic v GZDoomu s retro vzhledem (soubor patri do slozky s gzdoom.exe)
start "" gzdoom.exe -iwad freedoom2.wad -file sumice-demo.pk3 +vid_rendermode 4 +vid_scalemode 2 +vid_scale_linear 0 +gl_texture_filter 0 +gl_texture_filter_anisotropic 1 +gl_tonemap 5 +gl_lightmode 1 +st_scale 2
