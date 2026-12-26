#!/bin/bash
# rebuilds the player car: assets/fit.bin, assets/fit.json, assets/cars/fit_*.webp (about 10 s)
OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore python tools/pack_player.py
