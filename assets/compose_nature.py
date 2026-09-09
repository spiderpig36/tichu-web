"""Synthesize an original looping garden ambience without sampled recordings."""

from pathlib import Path
import subprocess
import tempfile
import wave
import numpy as np

RATE=32000
DURATION=64
ROOT=Path(__file__).resolve().parents[1]


def compose():
    """Create a seamless stereo bed of running water, bubbles and intermittent frogs.

    Returns:
        Floating-point stereo audio samples at RATE samples per second.
    """
    rng=np.random.default_rng(704)
    count=RATE*DURATION
    mix=np.zeros((count,2))
    frequencies=np.fft.rfftfreq(count,1/RATE)
    shape=(frequencies/(frequencies+180))**2/(1+(frequencies/2100)**2)
    t=np.arange(count)/RATE
    for channel in range(2):
        noise=np.fft.irfft(np.fft.rfft(rng.normal(size=count))*shape,n=count)
        noise/=np.std(noise)
        swell=.85+.1*np.sin(2*np.pi*t/DURATION*3+channel)+.05*np.sin(2*np.pi*t/DURATION*7)
        mix[:,channel]=noise*.035*swell
    for _ in range(460):
        duration=rng.uniform(.05,.2)
        local=np.arange(int(duration*RATE))/RATE
        frequency=rng.uniform(320,1300)
        phase=2*np.pi*frequency*(local+local**2*rng.uniform(1,3))
        envelope=(1-np.exp(-local*250))*np.exp(-local*rng.uniform(22,45))
        add_sound(mix,np.sin(phase)*envelope*rng.uniform(.018,.065),rng.uniform(0,DURATION),rng.uniform(-.8,.8))
    for start in (3.1,11.7,19.4,30.2,42.8,53.4,59.8):
        pitch=rng.uniform(135,220)
        pan=rng.uniform(-.75,.75)
        for pulse in range(int(rng.integers(2,5))):
            duration=rng.uniform(.22,.38)
            local=np.arange(int(duration*RATE))/RATE
            phase=2*np.pi*pitch*(local+.018*np.sin(local*19))
            voice=np.sin(phase)+.45*np.sin(phase*2)+.2*np.sin(phase*3)
            envelope=np.sin(np.pi*local/duration)**2*(.65+.35*np.sin(2*np.pi*29*local)**2)
            add_sound(mix,voice*envelope*.085,start+pulse*.44,pan)
    mix-=mix.mean(axis=0)
    return mix*.7/max(.7,np.max(np.abs(mix)))


def add_sound(mix, samples, onset, pan):
    """Mix an event into a circular stereo timeline with equal-power panning.

    Parameters:
        mix: Destination stereo samples, modified in place.
        samples: Mono event samples.
        onset: Start time in seconds.
        pan: Stereo position from -1 to 1.
    """
    indices=(round(onset*RATE)+np.arange(len(samples)))%len(mix)
    angle=(pan+1)*np.pi/4
    mix[indices,0]+=samples*np.cos(angle)
    mix[indices,1]+=samples*np.sin(angle)


def main():
    """Write the original nature soundtrack as a compact MP3.

    Raises:
        subprocess.CalledProcessError: If FFmpeg cannot encode the audio.
    """
    samples=compose()
    target=ROOT/'frontend/public/audio/garden-nature.mp3'
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/'nature.wav'
        with wave.open(str(source),'wb') as output:
            output.setnchannels(2)
            output.setsampwidth(2)
            output.setframerate(RATE)
            output.writeframes((samples*32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(source),'-codec:a','libmp3lame','-q:a','3','-metadata','title=Moon Gate — Garden Nature','-metadata','comment=Original synthesized running water, bubbles and frogs; no sampled recordings.',str(target)],check=True)
    print(f'Wrote {DURATION}s stereo ambience; peak {np.max(np.abs(samples)):.3f}; RMS {np.sqrt(np.mean(samples**2)):.3f}')


if __name__=='__main__':
    main()
