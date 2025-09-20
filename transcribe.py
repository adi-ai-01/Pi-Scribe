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
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-very-secret-key!'
socketio = SocketIO(app)

# *** NEW CODE FOR DAY 12 ***
# Create a global dictionary to store the highlight counts for each subtitle.
# The key will be the subtitle ID, and the value will be the count.
highlight_counts = {}
# *** END OF NEW CODE ***

# 3. Set up a queue for audio data
q = queue.Queue()

def transcription_thread():
    """
    This is the core function that runs in a background thread.
    It pulls audio data from the queue, feeds it to Vosk, and when it
    gets a final result, it broadcasts the subtitle over the WebSocket.
    """
    print("Loading Vosk model...")
    try:
        model = Model("model")
        device_info = sd.query_devices(None, 'input')
        samplerate = int(device_info['default_samplerate'])
        rec = KaldiRecognizer(model, samplerate)
        print("Vosk model loaded. Starting transcription thread.")

        with sd.RawInputStream(samplerate=samplerate, blocksize=8000, device=None,
                               dtype='int16', channels=1, callback=audio_callback):
            while True:
                data = q.get()
                if rec.AcceptWaveform(data):
                    result = json.loads(rec.Result())
                    if result.get('text'):
                        subtitle = {
                            'type': 'subtitle',
                            'id': str(uuid.uuid4()),
                            'text': result['text']
                        }
                        print(f"Emitting: {subtitle['text']}")
                        socketio.emit('subtitle', subtitle)
    except Exception as e:
        print(f"Error in transcription thread: {e}")
        print("This might be because no microphone is connected.")
        print("The server will continue to run, but transcription is paused.")

def audio_callback(indata, frames, time, status):
    """This function is called from the sounddevice thread for each audio block."""
    if status:
        print(status, file=sys.stderr)
    q.put(bytes(indata))

@app.route('/')
def index():
    """Serves the index.html file."""
    return render_template('index.html')

# *** MODIFIED CODE FOR DAY 12 ***
@socketio.on('highlight_request')
def handle_highlight_request(data):
    """
    Handles a click event from a client.
    It extracts the subtitle ID and increments its highlight count.
    """
    subtitle_id = data.get('id')
    if subtitle_id:
        # Get the current count (or 0 if it's the first time), increment it, and store it back.
        highlight_counts[subtitle_id] = highlight_counts.get(subtitle_id, 0) + 1
        print(f"Received highlight for ID: {subtitle_id}. New count: {highlight_counts[subtitle_id]}")
        # For debugging, you can print the whole dictionary
        # print(f"Current highlight counts: {highlight_counts}")
    else:
        print("Received highlight request but no 'id' was found in the data.")
# *** END OF MODIFIED CODE ***

if __name__ == '__main__':
    print("Starting transcription server...")
    socketio.start_background_task(target=transcription_thread)
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)

