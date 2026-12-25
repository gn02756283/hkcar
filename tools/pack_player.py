"""player's car only -> assets/fit.bin/.json (fast, no light maps)"""
import json,pack
from pack import SPECS
pack.car_mesh('fit'); s=SPECS['fit']; from carsdf import Car; c=Car('fit',**s)
open('assets/fit.bin','wb').write(pack.blob); json.dump(dict(mesh=pack.J['mesh'],cb=pack.CB['fit'],w=[s['rw'],s['L']/2-s['fo'],s['L']/2-s['fo']-s['wb'],s['W']/2-.16,c.rw+c.arch]),open('assets/fit.json','w'),separators=(',',':'))
print('fit.bin',len(pack.blob)//1024,'KB')
