"""Optional local push-to-talk adapters. No phone calls or calendar mutations."""
import hashlib
import base64
import subprocess
import io
import os
import sys
import gc
import threading
import time
import wave
from pathlib import Path
from urllib.request import Request as UrlRequest, urlopen

# Limit uploaded audio size and duration before decoding.
MAX_BYTES = 4 * 1024 * 1024
MAX_SECONDS = 25
SAMPLE_RATE = 16000
ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    'kokoro-v1.0.int8.onnx': 'ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c',
    'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}
BASE = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/'

class AudioInputError(ValueError):
    pass

def file_hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def ensure_voice_assets(allow_download=False):
    # Keep reusable model files on disk; verify their expected checksums.
    folder = ROOT / 'models' / 'voice'
    folder.mkdir(parents=True,exist_ok=True)
    for name, expected in ASSETS.items():
        path=folder/name
        if path.is_file() and file_hash(path)==expected:
            continue
        # Downloads are opt-in; an existing valid asset needs no network request.
        if not allow_download:
            raise RuntimeError(f'Missing or invalid voice asset: {name}. Start with the explicit download option.')
        print(f'Downloading public Kokoro asset: {name}',flush=True)
        tmp=path.with_suffix(path.suffix+'.part')
        try:
            req=UrlRequest(BASE+name,headers={'User-Agent':'Voqua-Voice-Demo/1.0'})
            with urlopen(req,timeout=60) as remote, tmp.open('wb') as out:
                # Download in fixed-size chunks and reject unexpected file sizes.
                total=0
                while chunk:=remote.read(1024*1024):
                    total+=len(chunk)
                    if total>150*1024*1024: raise RuntimeError('Unexpected asset size')
                    out.write(chunk)
            # Verify the complete file before replacing the cached model.
            if file_hash(tmp)!=expected: raise RuntimeError('Kokoro asset checksum mismatch')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return folder

def decode_audio(data):
    """Decode only short local audio containers into bounded 16 kHz mono PCM."""
    import av
    import numpy as np
    # Reject oversized input and identify the container from its file signature.
    if not data or len(data)>MAX_BYTES: raise AudioInputError('Audio must be 1 byte–4 MiB.')
    if data[:4]==b'RIFF' and data[8:12]==b'WAVE': fmt='wav'
    elif data[:4]==b'\x1aE\xdf\xa3': fmt='matroska'
    elif data[:4]==b'OggS': fmt='ogg'
    elif data[4:8]==b'ftyp': fmt='mov'
    else: raise AudioInputError('Use WAV, WebM, Ogg or MP4 audio.')
    pieces=[]; total=0
    try:
        # Accept a single audio stream, with no video or oversized duration.
        with av.open(io.BytesIO(data),mode='r',format=fmt,metadata_errors='ignore') as source:
            if len(source.streams.audio)!=1 or source.streams.video:
                raise AudioInputError('Expected exactly one audio stream and no video.')
            if source.duration and source.duration>MAX_SECONDS*av.time_base:
                raise AudioInputError(f'Audio must be at most {MAX_SECONDS} seconds.')
            # Resample speech to 16 kHz mono, the input format expected by Whisper.
            resampler=av.AudioResampler(format='s16',layout='mono',rate=SAMPLE_RATE)
            def append(frames):
                nonlocal total
                for frame in frames:
                    chunk=frame.to_ndarray().reshape(-1)
                    # Bound decoded samples as well as compressed input size.
                    total+=chunk.size
                    if total>SAMPLE_RATE*MAX_SECONDS: raise AudioInputError('Recording is too long.')
                    pieces.append(chunk)
            # Decode all frames and flush any remaining resampler output.
            for frame in source.decode(audio=0): append(resampler.resample(frame))
            append(resampler.resample(None))
    except (av.error.FFmpegError,ValueError,TypeError) as e:
        if isinstance(e,AudioInputError): raise
        raise AudioInputError('Cannot decode this audio file.') from e
    # Convert signed 16-bit audio to normalized float32 and reject silent audio.
    if total<SAMPLE_RATE//4: raise AudioInputError('Recording is too short.')
    pcm=np.concatenate(pieces).astype(np.float32)/32768.0
    if not np.isfinite(pcm).all() or np.sqrt(np.mean(pcm*pcm))<0.0005:
        raise AudioInputError('No audible speech detected.')
    return pcm

def configure_cuda_dlls():
    """Use NVIDIA wheels in this virtual environment; no global PATH changes."""
    # CUDA DLL discovery is needed only on Windows.
    if sys.platform != 'win32':
        return []
    folder = Path(sys.prefix) / 'Lib' / 'site-packages' / 'nvidia'
    dirs = sorted({str(p.parent) for p in folder.rglob('*.dll')})
    # Add NVIDIA runtime library directories to this process, not global settings.
    if dirs:
        os.environ['PATH'] = os.pathsep.join(dirs + [os.environ.get('PATH', '')])
    return [os.add_dll_directory(d) for d in dirs]

class VoiceEngine:
    """Serial inference, shared CPU models; never receives calendar credentials."""
    def __init__(self,allow_download=False):
        # Check the audio decoder before loading expensive voice models.
        from research.asr_compat import check_decoder
        check_decoder()
        self.dll_handles = configure_cuda_dlls()
        from faster_whisper import WhisperModel
        import ctranslate2
        from kokoro_onnx import Kokoro
        import onnxruntime as ort
        folder=ensure_voice_assets(allow_download)
        # A shared lock prevents simultaneous model inference in this process.
        self.guard=threading.Lock()
        requested=os.environ.get('VOQUA_STT_DEVICE','auto').lower()
        if requested not in ('auto','cpu','cuda'):
            raise ValueError('VOQUA_STT_DEVICE must be auto, cpu or cuda')
        # Prefer CUDA when detected, but keep CPU as the fallback.
        candidates=['cpu']
        if requested != 'cpu':
            try:
                if ctranslate2.get_cuda_device_count() > 0:
                    candidates.insert(0,'cuda')
            except Exception as e:
                print(f'CUDA detection unavailable: {e}',flush=True)
        # Load the English Whisper model in INT8 and reuse it for future turns.
        for device in candidates:
            try:
                self.stt=WhisperModel('base.en',device=device,compute_type='int8',
                    cpu_threads=4,num_workers=1,local_files_only=not allow_download)
                self.stt_device=device
                # Run a real speech sample during startup to confirm inference actually works.
                warm=self.transcribe((ROOT/'examples'/'asr_demo.wav').read_bytes())
                if 'appointment' not in warm['transcript'].lower():
                    raise RuntimeError('Whisper startup speech probe failed.')
                print(f'PASS: Whisper {device.upper()} INT8, sample in {warm["inference_seconds"]} s.',flush=True)
                break
            # If GPU warm-up fails, release the model and try CPU.
            except Exception as e:
                if device=='cpu': raise
                print(f'CUDA warm-up failed; falling back to CPU: {e}',flush=True)
                self.stt=None
                gc.collect()
        # Load the Kokoro ONNX model with bounded CPU thread settings.
        opts=ort.SessionOptions();opts.intra_op_num_threads=4;opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(folder/'kokoro-v1.0.int8.onnx'),sess_options=opts,
                                     providers=['CPUExecutionProvider'])
        self.tts=Kokoro.from_session(session,str(folder/'voices-v1.0.bin'))
        self.speak('Hello, how may I help you?')
        print('PASS: actual Whisper and Kokoro voice warm-up.',flush=True)

    def transcribe(self,data):
        # Decode incoming audio before measuring the model inference time.
        pcm=decode_audio(data)
        start=time.perf_counter()
        # Use one decoding beam and voice activity detection to reduce work.
        with self.guard:
            segments,_=self.stt.transcribe(pcm,language='en',beam_size=1,vad_filter=True,
                                             condition_on_previous_text=False)
            text=' '.join(seg.text.strip() for seg in segments).strip()
        # Reject empty or excessively long transcripts instead of guessing.
        if not text: raise AudioInputError('No speech recognized; record again or type the transcript.')
        if len(text)>1000: raise AudioInputError('Transcript is too long.')
        # Return recognized text, timing and device; this endpoint never writes bookings.
        return {'transcript':text,'audio_seconds':round(len(pcm)/SAMPLE_RATE,3),
                'inference_seconds':round(time.perf_counter()-start,3),'device':self.stt_device,'calendar_write':False}

    def speak(self,text):
        import numpy as np
        # Bound text length before generating neural speech.
        if not text.strip() or len(text)>1000: raise AudioInputError('Speech text must contain 1–1000 characters.')
        with self.guard:
            pcm,rate=self.tts.create(text,voice='af_sarah',speed=1.0,lang='en-us')
        # Validate the generated samples and expected output sample rate.
        if rate!=24000 or not len(pcm) or not np.isfinite(pcm).all():
            raise RuntimeError('Speech synthesis returned invalid PCM.')
        # Encode speech as a mono signed 16-bit WAV in memory.
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
            w.writeframes((np.clip(pcm,-1,1)*32767).astype('<i2').tobytes())
        return b.getvalue()

def speak_windows(text):
    """Offline Windows speech synthesis. The fixed command reads base64 from stdin."""
    if sys.platform != 'win32':
        raise RuntimeError('Windows local voice unavailable')
    command = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::ReadLine()))
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$w = New-Object IO.MemoryStream
try {
  $v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'en' } | Select-Object -First 1
  if (-not $v) { throw 'No installed English system voice' }
  $s.SelectVoice($v.VoiceInfo.Name)
  $s.Rate = 2
  $s.SetOutputToWaveStream($w)
  $s.Speak($text)
  $s.SetOutputToNull()
  [Console]::WriteLine([Convert]::ToBase64String($w.ToArray()))
} finally { $s.Dispose(); $w.Dispose() }
"""
    # Pass text via encoded stdin to a fixed Windows speech command.
    result = subprocess.run(
        [str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'),
         '-NoLogo','-NoProfile','-NonInteractive','-Command',command],
        input=base64.b64encode(text.encode('utf-8')).decode('ascii')+'\n',
        capture_output=True,text=True,timeout=12,check=True,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    # Decode and validate the returned WAV before sending audio to the browser.
    data=base64.b64decode(result.stdout.strip(),validate=True)
    with wave.open(io.BytesIO(data)) as wav:
        if wav.getnframes()<=0 or wav.getnchannels()<1: raise RuntimeError('Empty Windows audio')
    return data

def register_voice_routes(api,engine):
    from fastapi import HTTPException, Request
    from fastapi.responses import Response
    from pydantic import BaseModel, Field, ConfigDict
    from starlette.concurrency import run_in_threadpool
    # Validate the text request separately from incoming call requests.
    class SpeechRequest(BaseModel):
        model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
        text:str=Field(min_length=1,max_length=1000)

    @api.get('/demo/voice/sample.wav')
    def audio_sample():
        return Response((ROOT/'examples'/'asr_demo.wav').read_bytes(),media_type='audio/wav')

    @api.post('/demo/voice/transcribe')
    async def transcribe(request: Request):
        # Read the upload incrementally so oversized bodies can be rejected early.
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>MAX_BYTES: raise HTTPException(413,'Audio exceeds 4 MiB.')
            data.extend(chunk)
        # Move blocking inference off the async HTTP event loop.
        try: return await run_in_threadpool(engine.transcribe,bytes(data))
        except AudioInputError as e: raise HTTPException(422,str(e)) from None
        except Exception: raise HTTPException(503,'Speech recognition unavailable; type your transcript instead.') from None

    @api.post('/demo/voice/speak-fast')
    def speak_fast(body:SpeechRequest):
        # Expose fast system speech as an optional audio response.
        try: return Response(speak_windows(body.text),media_type='audio/wav')
        except Exception: raise HTTPException(503,'No usable local Windows English voice.') from None

    @api.post('/demo/voice/speak')
    def speak(body:SpeechRequest):
        # Return neural speech or an explicit error; the text reply remains available.
        try: return Response(engine.speak(body.text),media_type='audio/wav')
        except AudioInputError as e: raise HTTPException(422,str(e)) from None
        except Exception: raise HTTPException(503,'Speech synthesis unavailable; the text response remains visible.') from None
