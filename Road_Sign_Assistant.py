from flask import Flask, request, Response
import cv2
import numpy as np
import time

app = Flask(__name__)

latest_processed_frame = None

def detect_traffic_signs(frame):
    # Convert to HSV and isolate red colors
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 70, 50])
    upper_red2 = np.array([180, 255, 255])
    
    mask = cv2.inRange(hsv, lower_red1, upper_red1) + cv2.inRange(hsv, lower_red2, upper_red2)
    contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    
    for cnt in contours:
        if cv2.contourArea(cnt) > 400: # Ignore small background noise
            x, y, w, h = cv2.boundingRect(cnt)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(frame, "Sign Detected", (x, y - 10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    return frame

@app.route('/upload', methods=['POST'])
def receive_frame():
    global latest_processed_frame
    
    if not request.data:
        return "No image data", 400
    
    np_arr = np.frombuffer(request.data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    
    if frame is not None:
        latest_processed_frame = detect_traffic_signs(frame)

    return "OK", 200

def generate_stream():
    global latest_processed_frame
    while True:
        if latest_processed_frame is None:
            time.sleep(0.05)
            continue
            
        ret, buffer = cv2.imencode('.jpg', latest_processed_frame)
        if not ret:
            time.sleep(0.05)
            continue
            
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        
        time.sleep(0.03) # Cap at ~30 FPS

@app.route('/video_feed')
def video_feed():
    return Response(generate_stream(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def home():
    return '''
    <!DOCTYPE html>
    <html>
    <head><title>Local ESP32-CAM Stream</title></head>
    <body style="background:#111; color:#fff; text-align:center; padding-top:30px; font-family:sans-serif;">
        <h2>Local Hotspot Vision Stream</h2>
        <img src="/video_feed" style="border:3px solid #00ffcc; border-radius:8px; max-width:90%;" />
    </body>
    </html>
    '''

if __name__ == '__main__':
    # Binds to your computer's local IP address on port 5000
    app.run(host='0.0.0.0', port=5000, threaded=True)