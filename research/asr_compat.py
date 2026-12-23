"""Real Faster-Whisper decoder preflight; no model download, no calendar writes."""
import tempfile
import wave
from pathlib import Path
from importlib.metadata import version

EXPECTED = {"faster-whisper": "1.2.1", "av": "18.1.1", "jiwer": "4.0.0"}

def check_decoder():
    # Check the installed decoder-related dependency versions.
    for name, expected in EXPECTED.items():
        actual=version(name)
        if actual!=expected:
            raise RuntimeError(f"{name} {actual} is not the validated {expected}; install requirements-asr.txt")
    import numpy as np
    from faster_whisper.audio import decode_audio
    # Exercise the exact file decoder that was failing, including mono conversion
    # and resampling. This generated signal is NOT a speech-recognition test.
    # Generate a deterministic stereo WAV fixture for the compatibility probe.
    with tempfile.TemporaryDirectory(prefix='voqua-asr-check-') as directory:
        path=Path(directory)/'decoder-probe.wav'
        sr=24000
        t=np.arange(sr,dtype=np.float64)/sr
        pcm=(np.sin(2*np.pi*440*t)*8000).astype('<i2')
        with wave.open(str(path),'wb') as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr)
            w.writeframes(np.column_stack((pcm,pcm)).tobytes())
        # Decode and resample the fixture; verify its dtype, length and finite values.
        decoded=decode_audio(str(path),sampling_rate=16000)
        if (decoded.dtype!=np.float32 or decoded.shape!=(16000,) or
            not np.isfinite(decoded).all() or not np.any(decoded)):
            raise RuntimeError('Decoder output is not valid 16 kHz mono float32 audio')
    print('PASS: actual Faster-Whisper/PyAV WAV decode, 24 kHz stereo -> 16 kHz mono float32.',flush=True)

if __name__=='__main__':
    check_decoder()
