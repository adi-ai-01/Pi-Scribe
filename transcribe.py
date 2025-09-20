# 1. Import everything needed from both previous scripts
import queue
import sys
import json
import uuid  # Used to create unique IDs for subtitles
import sounddevice as sd
from vosk import Model, KaldiRecognizer
from flask import Flask, render_template
from flask_socketio import SocketIO

# 2. Set up the Flask server and SocketIO
#    This part is from your Day 4 script.
app = Flask(__name__)
# A secret key is required for SocketIO to work.
app.config['SECRET_KEY'] = 'your-very-secret-key!'
socketio = SocketIO(app)

# 3. Set up a queue for audio data
#    This allows the audio recording (which runs in a separate thread)
#    to safely pass data to the transcription thread.
q = queue.Queue()

def transcription_thread():
    """
    This is the core function that runs in a background thread.
    It pulls audio data from the queue, feeds it to Vosk, and when it
    gets a final result, it broadcasts the subtitle over the WebSocket.
    """
    print("Loading Vosk model...")
    model = Model("model")
    device_info = sd.query_devices(None, 'input')
    samplerate = int(device_info['default_samplerate'])
    rec = KaldiRecognizer(model, samplerate)
    print("Vosk model loaded. Starting transcription thread.")

    # 4. The main transcription loop
    with sd.RawInputStream(samplerate=samplerate, blocksize=8000, device=None,
                           dtype='int16', channels=1, callback=audio_callback):
        
        while True:
            # Get audio data from the queue
            data = q.get()
            
            # Feed the audio data to the recognizer
            if rec.AcceptWaveform(data):
                # When a final result is ready, process it
                result = json.loads(rec.Result())
                
                # Only emit a subtitle if text was actually recognized
                if result.get('text'):
                    subtitle = {
                        'type': 'subtitle',
                        'id': str(uuid.uuid4()),  # Generate a unique ID
                        'text': result['text']
                    }
                    # For debugging: print it to the server console
                    print(f"Emitting: {subtitle['text']}")
                    
                    # 5. Broadcast the subtitle to all connected clients
                    socketio.emit('subtitle', subtitle)

def audio_callback(indata, frames, time, status):
    """This function is called from the sounddevice thread for each audio block."""
    if status:
        print(status, file=sys.stderr)
    # Simply put the raw audio data into our queue
    q.put(bytes(indata))

# 6. Standard Flask route for the main page
@app.route('/')
def index():
    """Serves the index.html file."""
    # This assumes you still have the 'templates' folder from Day 4
    return render_template('index.html')

if __name__ == '__main__':
    print("Starting transcription server...")
    # 7. Start the transcription logic in a background thread
    socketio.start_background_task(target=transcription_thread)
    
    # 8. Start the Flask-SocketIO web server
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)

