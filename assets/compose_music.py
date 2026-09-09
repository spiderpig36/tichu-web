"""Compose an original looping pentatonic piece with synthesized Chinese-inspired strings."""

from pathlib import Path
import subprocess
import tempfile
import wave
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RATE=32000
BEAT=60/72
DURATION=BEAT*4*24
SAMPLES=round(DURATION*RATE)
RNG=np.random.default_rng(187)
MIX=np.zeros((SAMPLES,2),dtype=np.float64)


def pluck(midi, start, velocity=.5, pan=0, bass=False, bend=0):
    """Synthesize a resonant plucked string and mix its decay across the loop boundary.

    Parameters:
        midi: Equal-tempered MIDI pitch.
        start: Onset in beats.
        velocity: Note amplitude.
        pan: Stereo position from minus one to one.
        bass: Whether to use a darker guqin-like register.
        bend: Post-pluck upward pitch inflection in semitones.
    """
    duration=5.5 if bass else 3.6
    t=np.arange(round(duration*RATE))/RATE
    frequency=440*2**((midi-69)/12)
    inflection=bend*np.sin(np.minimum(t/.75,1)*np.pi)*np.exp(-t*.75)
    vibrato=.025*np.sin(2*np.pi*4.4*t)*np.minimum(t,1)
    phase=np.cumsum(frequency*2**((inflection+vibrato)/12))/RATE*2*np.pi
    signal=np.zeros_like(t)
    for harmonic in range(1,15):
        weight=np.sin(harmonic*.21*np.pi)/(harmonic**(1.25 if bass else .95))
        decay=np.exp(-t*(.7+harmonic*.18 if bass else 1+harmonic*.26))
        signal+=weight*decay*np.sin(phase*harmonic*np.sqrt(1+.00012*harmonic**2))
    signal+=RNG.normal(0,.09,len(t))*np.exp(-t*100)
    signal*=np.minimum(t/.003,1)*velocity*.24
    signal*=np.minimum((duration-t)/.12,1)
    position=(round(start*BEAT*RATE)+np.arange(len(t)))%SAMPLES
    gains=np.array([np.cos((pan+1)*np.pi/4),np.sin((pan+1)*np.pi/4)])
    MIX[position]+=signal[:,None]*gains


PHRASES=[[(0,74,1),(1.5,78,.8),(2.5,81,.7)],[(.5,83,.85),(2,81,.65),(3,78,.7)],[(0,76,.8),(1,78,.65),(2.5,74,.9)],[(0,71,.7),(2,69,.55)],[(.5,74,.8),(1.5,76,.7),(2,78,.8),(3.25,81,.6)],[(0,86,.75),(1.5,83,.65),(3,81,.8)],[(0,78,.75),(1,76,.6),(2.5,74,.7)],[(0,71,.6),(2,74,.8)]]
for bar in range(24):
    base=bar*4
    root=[50,50,47,45,50,47,45,50][bar%8]
    pluck(root,base,.45,-.35,True)
    pluck(root+12,base+2.5,.22,-.45,True)
    if bar%2==0:
        for offset,pitch in ((.75,root+19),(1.5,root+24),(2.25,root+19)):
            pluck(pitch,base+offset,.18,.45)
    for onset,pitch,strength in PHRASES[bar%8]:
        if bar>=16 and bar%3==1:pitch+=12
        pluck(pitch,base+onset,strength*.65,.12,bend=.45 if onset==0 else .08)
    if bar%8 in (3,7):
        for step in range(7):
            pluck(81 if bar%8==3 else 78,base+3+step*.12,.12*(1-step*.06),.35)
    if bar in (5,13,21):
        for step,pitch in enumerate((74,76,78,81,83)):
            pluck(pitch,base+3.2+step*.09,.16,.55)

DRY=MIX.copy()
for delay,level in ((.071,.12),(.113,.1),(.193,.075),(.307,.06),(.479,.04),(.683,.028)):
    MIX+=np.roll(DRY[:,::-1],round(delay*RATE),axis=0)*level
MIX-=MIX.mean(axis=0)
MIX=np.tanh(MIX*1.35)
MIX*=.72/np.max(np.abs(MIX))
output=ROOT/'frontend/public/audio'
output.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as temp:
    wav=Path(temp)/'moon-gate.wav'
    with wave.open(str(wav),'wb') as stream:
        stream.setnchannels(2)
        stream.setsampwidth(2)
        stream.setframerate(RATE)
        stream.writeframes((MIX*32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(wav),'-codec:a','libmp3lame','-q:a','3','-metadata','title=Moon Gate — Original Garden Study','-metadata','comment=Original composition; synthesized plucked strings inspired by guzheng, pipa and guqin. No sampled recordings.',str(output/'moon-gate.mp3')],check=True)
print(f'Wrote {DURATION:.0f} seconds of original stereo music; peak {np.max(np.abs(MIX)):.3f}')
