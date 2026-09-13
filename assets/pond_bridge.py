"""Build an arched pond crossing that clears the stone shoreline."""

import math

from garden_geometry import box, beam


def pond_bridge(deck, rail, support):
    """Build a long arched bridge with landings beyond both stone banks.

    Parameters:
        deck: Wooden deck material.
        rail: Handrail and post material.
        support: Stone landing material.
    """
    count = 25
    start, end = -15.15, -4.65
    step = (end-start)/(count-1)
    for i in range(count):
        x = start+i*step
        z = .22+.95*math.sin(i/(count-1)*math.pi)
        box('Arched bridge plank',(x,-2,z),(step-.01,1.65,.12),deck)
        if i%4 == 0:
            for y in (-2.85,-1.15):
                beam('Bridge rail post',(x,y,z),(x,y,z+.8),.065,rail)
        if i:
            previous = .22+.95*math.sin((i-1)/(count-1)*math.pi)
            for y in (-2.85,-1.15):
                beam('Bridge handrail',(x-step,y,previous+.8),(x,y,z+.8),.06,rail)
    for x in (start,end):
        box('Bridge bank landing',(x,-2,.055),(.58,1.8,.21),support)
