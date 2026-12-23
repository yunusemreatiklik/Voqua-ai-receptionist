"""Transcribe a short local WAV with actual Whisper; no booking or network upload."""
import argparse
from pathlib import Path
from .asr_compat import check_decoder
from .voqua_eval import words

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--wav',type=Path,default=Path(__file__).resolve().parents[1]/'examples'/'asr_demo.wav')
    p.add_argument('--model',default='base.en')
    p.add_argument('--allow-model-download',action='store_true')
    p.add_argument('--verify-sample',action='store_true',help='Check the supplied synthesized demonstration only')
    a=p.parse_args()
    check_decoder()
    # Validate the sample path before running speech recognition.
    if not a.wav.is_file(): raise FileNotFoundError(a.wav)
    if a.verify_sample and a.wav.resolve()!= (Path(__file__).resolve().parents[1]/'examples'/'asr_demo.wav').resolve():
        p.error('--verify-sample is only for the supplied synthetic sample')
    from faster_whisper import WhisperModel
    # Load a small English model for CPU INT8 inference.
    m=WhisperModel(a.model,device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,
                   local_files_only=not a.allow_model_download)
    segments,_=m.transcribe(str(a.wav),language='en',beam_size=1,vad_filter=True,condition_on_previous_text=False)
    text=' '.join(segment.text.strip() for segment in segments)
    if not text: raise RuntimeError('No speech recognized in this sample')
    print('TRANSCRIPT:',text,flush=True)
    # Compare recognition against the known synthetic sample when verification is enabled.
    if a.verify_sample:
        from jiwer import wer
        error=wer(words('I would like to book an appointment.'),words(text))
        print(f'Single synthetic-sample WER: {error:.3f} (not a corpus accuracy estimate)',flush=True)
        if error!=0: raise SystemExit(1)
    print('PASS: real local transcription; no calendar request was sent.',flush=True)

if __name__=='__main__': main()
