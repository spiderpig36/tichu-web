"""Synthesize original creature cues without samples or external sound libraries."""

from pathlib import Path
import math
import random
import struct
import wave

RATE=32000
OUTPUT=Path(__file__).resolve().parents[1]/'frontend/public/audio'
OUTPUT.mkdir(parents=True,exist_ok=True)


def create_sound(kind,duration):
    """Write a peak-limited mono creature cue with smoothly faded edges.

    Parameters:
        kind: Dragon, phoenix, dog or bird sound identifier.
        duration: Sound length in seconds.
    """
    rng=random.Random(kind)
    values=[]
    phase=0
    noise=0
    for i in range(round(duration*RATE)):
        t=i/RATE
        noise=.86*noise+.14*rng.uniform(-1,1)
        if kind=='dragon':
            frequency=95-40*t/duration+7*math.sin(19*t)
            phase+=math.tau*frequency/RATE
            value=(math.sin(phase)+.4*math.sin(phase*2.02)+noise*2)*(.65+.35*math.sin(29*t)**2)*math.exp(-1.4*t)
        elif kind=='phoenix':
            frequency=540+900*t/duration
            phase+=math.tau*frequency/RATE
            value=(math.sin(phase)*.4+math.sin(phase*1.5)*.23+math.sin(phase*2)*.15+noise*.45)*math.sin(math.pi*t/duration)**1.3
        elif kind=='dog':
            pulse=sum(math.exp(-((t-start)/.085)**2) for start in (.14,.43))
            phase+=math.tau*(150+35*math.sin(22*t))/RATE
            value=pulse*(math.sin(phase)+.5*math.sin(phase*2.7)+noise*1.5)
        else:
            local=t%.24
            frequency=1700+1400*math.sin(math.pi*min(local/.15,1))
            phase+=math.tau*frequency/RATE
            value=math.sin(phase)*math.sin(math.pi*min(local/.16,1))**2*math.exp(-.9*t)
        fade=min(1,t/.025,(duration-t)/.08)
        values.append(value*fade)
    gain=.62/max(abs(v) for v in values)
    with wave.open(str(OUTPUT/f'{kind}.wav'),'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(b''.join(struct.pack('<h',round(v*gain*32767)) for v in values))


for kind,duration in [('dragon',1.65),('phoenix',1.5),('dog',.85),('bird',.78)]:
    create_sound(kind,duration)
