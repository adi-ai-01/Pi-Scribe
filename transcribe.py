# 1. Import everything needed
import queue
import sys
import json
import uuid
import time
from threading import Lock
import sounddevice as sd
from vosk import Model, KaldiRecognizer
from flask import Flask, render_template, request # <-- Import request
from flask_socketio import SocketIO, emit

# 2. Set up the Flask server and SocketIO
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-very-secret-key!'
socketio = SocketIO(app)

# 3. New Data Structures for Word-Level Highlights
# This structure will store { subtitle_id: { word_index: [user_id1, user_id2, ...] } }
word_highlights = {}
subtitle_history = []
data_lock = Lock()

# 4. Transcription Thread (using the fake generator for testing)
q = queue.Queue()

def transcription_thread():
    print("Starting FAKE transcription thread for testing...")
    fake_sub_counter = 1
    while True:
        text = f"This is test subtitle number {fake_sub_counter}."
        words = text.split()
        subtitle = {
            'type': 'subtitle',
            'id': str(uuid.uuid4()),
            'text': text,
            'words': words # Send the words pre-split
        }
        with data_lock:
            subtitle_history.append(subtitle)
        print(f"Emitting fake subtitle: {subtitle['text']}")
        socketio.emit('subtitle', subtitle)
        fake_sub_counter += 1
        time.sleep(5)

def audio_callback(indata, frames, time, status):
    if status:
        print(status, file=sys.stderr)
    q.put(bytes(indata))

# 5. Flask Routes and SocketIO Handlers
@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    print(f"Client connected with sid: {request.sid}")
    with data_lock:
        history_payload = {
            'subtitles': list(subtitle_history),
            'highlights': dict(word_highlights)
        }
    emit('history', history_payload)
    print("History sent to new client.")

@socketio.on('highlight_request')
def handle_highlight_request(data):
    user_id = request.sid # Use the unique session ID for each user
    sub_id = data.get('subtitle_id')
    word_idx = data.get('word_index')

    if None in [sub_id, word_idx]:
        print("Invalid highlight request received.")
        return

    with data_lock:
        # Navigate or create the data structure
        if sub_id not in word_highlights:
            word_highlights[sub_id] = {}
        if word_idx not in word_highlights[sub_id]:
            word_highlights[sub_id][word_idx] = []
        
        # Add user to the list only if they haven't highlighted this word before
        if user_id not in word_highlights[sub_id][word_idx]:
            word_highlights[sub_id][word_idx].append(user_id)
            
            # The new count is the number of unique users
            new_count = len(word_highlights[sub_id][word_idx])

            print(f"User {user_id[:5]} highlighted word {word_idx} in sub {sub_id[:5]}. New count: {new_count}")

            # Prepare update message to broadcast
            update_message = {
                'type': 'highlight_update',
                'subtitle_id': sub_id,
                'word_index': word_idx,
                'count': new_count
            }
            # Broadcast the update to everyone
            socketio.emit('highlight_update', update_message)
        else:
            print(f"User {user_id[:5]} tried to re-highlight word {word_idx}. Ignored.")


if __name__ == '__main__':
    print("Starting transcription server...")
    # Using the fake generator for now. To switch back, change the target function.
    socketio.start_background_task(target=transcription_thread)
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)

