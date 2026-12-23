"""Loopback-only interview demo. External writes require an explicit test-mode flag."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import webbrowser

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    # CLI options select local or controlled external mode and optional voice features.
    parser.add_argument('--port', type=int, default=0, help='0 selects a free local port')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--external-test',action='store_true',help='Explicitly enable real test Cal.com calendar writes')
    parser.add_argument('--voice', action='store_true',help='Enable local Whisper and Kokoro')
    parser.add_argument('--allow-voice-download',action='store_true',help='Allow public model weights to download if missing')
    model_args=parser.add_mutually_exclusive_group()
    model_args.add_argument('--model-path', type=Path, help='Optional trusted, locally trained CLINC joblib artifact')
    model_args.add_argument('--bundled-model', action='store_true', help='Verify and use the original candidate-supplied model in this private package')
    args = parser.parse_args()
    # Require explicit voice test mode and dedicated calendar configuration for external writes.
    if args.external_test:
        if not args.voice:
            parser.error('--external-test requires --voice')
        if not os.environ.get('CALCOM_EVENT_TYPE_ID','').isdigit() or int(os.environ['CALCOM_EVENT_TYPE_ID'])<=0:
            parser.error('Set CALCOM_EVENT_TYPE_ID for the dedicated test event')
        if '@' not in os.environ.get('CALCOM_TEST_EMAIL',''):
            parser.error('Set CALCOM_TEST_EMAIL to your controlled email')
    # These variables may be left behind by a previous external demo.
    os.environ.pop('VOQUA_CLINC_MODEL', None)
    os.environ['VOQUA_OLLAMA'] = '0'
    from app.main import create_app
    nlu = None
    model_path = args.model_path
    # Verify the trusted model checksum and dependency version before loading it.
    if args.bundled_model:
        model_path = ROOT / 'models' / 'clinc_intent.joblib'
        if hashlib.sha256(model_path.read_bytes()).hexdigest() != '24fc4afdc4aba5c38f368822b90c28ca9d6bf4ba51860675eaf6c3a2b5c64c80':
            raise RuntimeError('Bundled CLINC model integrity check failed; obtain the original trusted file.')
        import sklearn
        if sklearn.__version__ != '1.10.0':
            raise RuntimeError('Use the original scikit-learn 1.10.0 dependency.')
    # Initialize the classifier and check that it actually produces inference scores.
    if model_path:
        from app.clinc_nlu import ClincNlu
        nlu = ClincNlu.from_path(model_path)
        # Confirm actual inference before exposing the session, not a label accuracy claim.
        label, score, margin = nlu.classify('Could I change my appointment?')
        if score is None or margin is None or (args.bundled_model and len(nlu.labels)!=151):
            raise RuntimeError('CLINC inference or model class validation failed.')
    voice=None
    # Warm the voice engine only if voice mode is requested.
    if args.voice:
        from app.voice import VoiceEngine
        voice=VoiceEngine(allow_download=args.allow_voice_download)
    with tempfile.TemporaryDirectory(prefix='voqua-interview-') as directory:
        # Use a fresh local database or a persistent audit ledger for external test bookings.
        mode='calcom' if args.external_test else 'local'
        db=ROOT/'data'/('calcom-voice-'+os.environ['CALCOM_EVENT_TYPE_ID']+'.sqlite3') if args.external_test else Path(directory)/'demo.sqlite3'
        app = create_app(db_path=db, mode=mode, tz='Europe/Istanbul', nlu=nlu, voice=voice,
                         allow_external_voice=args.external_test)
        # Bind to loopback and let the OS assign a free port when requested.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(('127.0.0.1', args.port))
            port = sock.getsockname()[1]
            sock.listen(128)
            url = f'http://127.0.0.1:{port}'
            # Start a local Uvicorn server using the selected socket.
            server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port,
                                                   access_log=False))
            print(f'Interview demo: {url}', flush=True)
            if args.external_test:
                print('CAL.COM REAL TEST calendar. Confirm only synthetic appointments. Persistent audit database.',flush=True)
            else:
                print('LOCAL simulation, fresh temporary database. No real calendar writes.', flush=True)
            # Open the browser only after the application reports that it has started.
            if not args.no_browser:
                def open_when_ready():
                    for _ in range(100):
                        if server.started:
                            webbrowser.open(url)
                            return
                        if server.should_exit:
                            return
                        time.sleep(.1)
                threading.Thread(target=open_when_ready, daemon=True).start()
            server.run(sockets=[sock])

if __name__ == '__main__':
    main()
