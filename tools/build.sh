#!/bin/bash
# full rebuild: cars -> light bake -> textures -> packed assets.   usage: tools/build.sh [cars] [bake] [tex]
BL="${BLENDER:-/d/Blender Foundation/Blender 5.3/blender.exe}"; export PYTHONWARNINGS=ignore
case " $* " in *" cars "*) OMP_NUM_THREADS=1 python tools/make_cars.py >/dev/null && "$BL" -b --factory-startup --python tools/bl_cars.py 2>&1 | grep -E "Error" ;; esac
case " $* " in *" bake "*) "$BL" -b --factory-startup --python tools/bl_bake.py -- ${SPP:-1024} 2048 2>&1 | grep -E "Error|DONE" ;; esac
case " $* " in *" tex "*) python tools/textures.py macro paint_atlas plates labels ;; esac
python tools/pack.py | tail -1; echo BUILD_OK
