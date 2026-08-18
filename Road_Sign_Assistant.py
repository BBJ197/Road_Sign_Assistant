from flask import Flask, request, Response
import cv2
import numpy as np

app = Flask(__name__)

# Global buffer to hold the latest frame
latest_frame = None

@app.route('/upload', methods=['POST'])
def receive_frame():
    global latest_frame
    img_data = request.data
    if not img_data:
        return "No image data", 400
    
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    
    if frame is None:
        return "Invalid image", 400

    # Store frame for web streaming
    latest_frame = frame

    return "OK", 200

def generate_stream():
    global latest_frame
    while True:
        if latest_frame is not None:
            # Encode frame back to JPEG for the browser
            ret, buffer = cv2.imencode('.jpg', latest_frame)
            if not ret:
                continue
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/video_feed')
def video_feed():
    return Response(generate_stream(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def home():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>ESP32-CAM Live Video Stream</title>
        <style>
            body { font-family: sans-serif; text-align: center; background: #111; color: #fff; padding-top: 30px; }
            img { border: 3px solid #00ffcc; border-radius: 8px; max-width: 90%; }
        </style>
    </head>
    <body>
        <h2>ESP32-CAM Live Stream (Internet Feed)</h2>
        <img src="/video_feed" alt="Waiting for camera stream..." />
    </body>
    </html>
    '''

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=80)