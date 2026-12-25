#!/bin/bash
BL="${BLENDER:-/d/Blender Foundation/Blender 5.3/blender.exe}"; export PYTHONWARNINGS=ignore
python tools/make_cars.py fit && "$BL" -b --factory-startup --python tools/bl_cars.py -- fit 2>&1 | grep -E "Error|CAR" ; python tools/pack_player.py
