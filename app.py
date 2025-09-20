# 1. Import the necessary classes
#    We now need render_template to serve the HTML file.
from flask import Flask, render_template
from flask_socketio import SocketIO, emit

# 2. Create an instance of the Flask class and wrap it with SocketIO
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key!'
socketio = SocketIO(app)

# 3. Define a standard Flask route
#    This function now serves our new index.html file.
@app.route('/')
def index():
    return render_template('index.html')

# 4. Define a SocketIO event handler (this part is unchanged)
@socketio.on('message')
def handle_message(data):
    # This function is triggered when a client sends an event named 'message'.
    # 'data' will contain whatever payload the client sent.
    print('received message: ' + str(data))
    # 'emit' sends an event back to the client.
    # Here, we send an event named 'response' with the same data we received.
    emit('response', data)

# 5. Run the application using the SocketIO server
if __name__ == '__main__':
    # It's important to use socketio.run() instead of app.run()
    # to enable WebSocket support.
    socketio.run(app, host='0.0.0.0', port=5001, debug=True)
