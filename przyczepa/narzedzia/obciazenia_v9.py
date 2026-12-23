"""Screening statyczny V8; nie jest MES ani dopuszczeniem do produkcji."""
import itertools
import json
import math

def reactions(empty, empty_cg, axle, hitch, loads):
    if axle <= hitch or empty <= 0 or any(m < 0 for m, x in loads):
        raise ValueError("Nieprawidlowe dane")
    total = empty + sum(m for m, x in loads)
    hook = (empty * (axle-empty_cg) + sum(m*(axle-x) for m,x in loads))/(axle-hitch)
    return total, hook, total-hook

def run():
    cases = []
    for m, front, shift in itertools.product((150, 250, 317, 400, 469.1), (.35,.475,.60), (-250,-100,0,100,250)):
        cg = 1200 + 1665*(1-front)+shift
        total, hook, axle = reactions(280.9,1982,2180,-75,[(m,cg)])
        cases.append(dict(payload=m, front=front, shift_mm=shift, total=total, hook=hook, axle=axle,
                          screening_ok=total<=750+1e-8 and 0<hook<=75 and 0<axle<=750))
    return cases

def test():
    t,h,a = reactions(280.9,1982,2180,-75,[(317,1200+1665*.525)])
    assert math.isclose(t,597.9)
    assert abs(h-39.6)<.2
    assert math.isclose(h+a,t)
    _,h2,_ = reactions(280.9,1982,2180,-75,[(317,1200+1665*.525+100)])
    assert math.isclose(h-h2,317*100/2255)
    assert len(run())==75

if __name__ == "__main__":
    test()
    cases=run()
    print(json.dumps(dict(status="NO-GO", assumptions="Geometry and masses from V8; hypothetical CG positions, not checked for physical fit; hitch vehicle limit unknown", cases=cases), indent=2))
