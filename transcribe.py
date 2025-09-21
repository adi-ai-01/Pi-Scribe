# 1. Import everything needed
import eventlet
eventlet.monkey_patch() # <-- This is the crucial line

import queue
import sys
import json
import uuid
import time
import os
from threading import Lock
import sounddevice as sd
from vosk import Model, KaldiRecognizer
from flask import Flask, render_template, session
from flask_socketio import SocketIO, emit, join_room, leave_room, send
import google.generativeai as genai

# 2. Set up the Flask server and SocketIO
app = Flask(__name__)
# A secret key is needed for session management
app.config['SECRET_KEY'] = 'your-very-secret-key-for-pi-scribe!'
socketio = SocketIO(app)

# --- NEW: CONFIGURE GEMINI API ---
# IMPORTANT: Replace "YOUR_API_KEY_HERE" with your actual Gemini API key.
# For better security, consider using an environment variable later.
API_KEY = "AIzaSyCnmApoUZrqiaXYHHGwTLIoRMnIuOJdbcA" 
try:
    genai.configure(api_key=API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash-latest')
    print("Gemini API configured successfully.")
except Exception as e:
    model = None
    print(f"Error configuring Gemini API: {e}")
    print("AI features will be disabled. Please check your API key.")


# 3. Data Storage
subtitle_history = []
highlight_counts = {}
ai_question_history = [] # <-- Add this list
data_lock = Lock()

# --- FAKE TRANSCRIPTION THREAD FOR TESTING ---
# In a real scenario, you'd replace this with the Vosk microphone logic
def transcription_thread():
    print("Starting FAKE transcription thread for testing...")
    fake_sub_counter = 1
    while True:
        # Create a new fake subtitle line
        line = f"This is test subtitle number {fake_sub_counter} for our project."
        words = line.split()
        
        subtitle = {
            'id': str(uuid.uuid4()),
            'words': words
        }
        
        # Use the lock when modifying shared data
        with data_lock:
            subtitle_history.append(subtitle)
        
        # Broadcast it to all clients
        print(f"Emitting fake subtitle: {line}")
        socketio.emit('subtitle', subtitle)
        
        fake_sub_counter += 1
        time.sleep(4) # Wait for 4 seconds before creating the next one

# 5. Flask Routes and SocketIO Handlers
@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    # Assign a unique session ID to each user
    session['user_id'] = str(uuid.uuid4())
    print(f"Client connected with user_id: {session['user_id']}")
    
    # Send the history to the newly connected client
    with data_lock:
        history_payload = {
            'subtitles': list(subtitle_history),
            'highlights': dict(highlight_counts),
            'ai_questions': list(ai_question_history) # <-- Add AI questions
        }
    emit('history', history_payload)

@socketio.on('highlight_request')
def handle_highlight_request(data):
    subtitle_id = data.get('subtitle_id')
    word_index = data.get('word_index')
    user_id = session.get('user_id')

    if subtitle_id is not None and word_index is not None and user_id:
        with data_lock:
            # Ensure nested dictionaries exist
            highlight_counts.setdefault(subtitle_id, {})
            highlight_counts[subtitle_id].setdefault(word_index, [])
            
            # Add user_id to the list of highlighters, only if not already present
            if user_id not in highlight_counts[subtitle_id][word_index]:
                highlight_counts[subtitle_id][word_index].append(user_id)
            
            # Get the new count (number of unique users)
            new_count = len(highlight_counts[subtitle_id][word_index])

            update_message = {
                'subtitle_id': subtitle_id,
                'word_index': word_index,
                'count': new_count
            }
        
        print(f"Highlight from {user_id} for word {word_index} in sub {subtitle_id}. New count: {new_count}")
        socketio.emit('highlight_update', update_message)
    else:
        print("Received invalid highlight request.")

# --- MODIFIED HANDLER FOR AI QUESTION REQUESTS ---
@socketio.on('manual_question_request')
def handle_manual_question(data):
    """
    Receives a request, finds the context sentence, and triggers the Gemini API call.
    """
    user_id = session.get('user_id', 'Unknown User')
    word_text = data.get('word_text')
    subtitle_id = data.get('subtitle_id')
    
    if not model:
        print("Gemini model not available. Cannot generate question.")
        emit('error_message', {'message': 'AI service is currently unavailable.'})
        return

    if not all([user_id, word_text, subtitle_id]):
        print("Invalid manual question request received.")
        return

    context_sentence = ""
    # Find the full sentence from history to provide context to the AI
    with data_lock:
        for sub in subtitle_history:
            if sub['id'] == subtitle_id:
                context_sentence = " ".join(sub['words'])
                break
    
    if not context_sentence:
        print(f"Could not find subtitle with ID {subtitle_id} to generate a question.")
        return

    print(f"Request from {user_id} for '{word_text}' in sentence: '{context_sentence}'")

    # Call the Gemini API in a background thread to avoid blocking the server
    socketio.start_background_task(
        target=generate_and_broadcast_question, 
        context_sentence=context_sentence, 
        word_text=word_text
    )

def generate_and_broadcast_question(context_sentence, word_text):
    """Helper function to call the API and broadcast the result."""
    try:
        prompt = (
            "You are an assistant that generates insightful questions based on a transcript. "
            f"Given the following sentence from a discussion: '{context_sentence}'\n\n"
            f"Generate a single, concise, open-ended follow-up question that is directly inspired by the keyword '{word_text}'. "
            "The question should encourage deeper thought or clarification. Do not add any preamble like 'Here is a question:'. "
            "Just provide the question itself."
        )
        
        response = model.generate_content(prompt)
        ai_question_text = response.text.strip()

        # Create a new question object
        new_question = {
            'id': str(uuid.uuid4()),
            'text': ai_question_text,
            'votes': 0 
        }

        # Add to history and broadcast
        with data_lock:
            ai_question_history.append(new_question)
        
        print(f"Broadcasting new AI question: {ai_question_text}")
        socketio.emit('new_ai_question', new_question)

    except Exception as e:
        print(f"An error occurred while calling the Gemini API: {e}")
        socketio.emit('error_message', {'message': 'Failed to generate AI question.'})


if __name__ == '__main__':
    print("Starting transcription server...")
    # This background task now works correctly with eventlet
    socketio.start_background_task(target=transcription_thread)
    # MODIFIED: We now tell socketio to use the eventlet async server
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)

