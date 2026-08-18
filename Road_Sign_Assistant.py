from flask import Flask, request, Response
import cv2
import numpy as np
import time

app = Flask(__name__)

# Global variable to hold the latest processed frame
latest_processed_frame = None

def detect_traffic_signs(frame):
    """
    OpenCV Vision Pipeline: Detects red traffic signs and draws bounding boxes.
    """
    # 1. Convert BGR to HSV for easier color filtering
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # 2. Define OpenCV HSV range for RED (Red wraps around the 0-180 hue scale)
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 70, 50])
    upper_red2 = np.array([180, 255, 255])
    
    # Create masks to isolate red pixels
    mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
    mask = mask1 + mask2
    
    # 3. Find contours (shapes) in the red mask
    contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area > 400: # Filter out small background noise
            # 4. Draw bounding box and label on the actual frame
            x, y, w, h = cv2.boundingRect(cnt)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(frame, "Sign Detected", (x, y - 10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            
    return frame

@app.route('/upload', methods=['POST'])
def receive_frame():
    global latest_processed_frame
    
    img_data = request.data
    if not img_data:
        return "No image data", 400
    
    # Decode the JPEG sent by the ESP32-CAM
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    
    if frame is None:
        return "Invalid image", 400

    # --- RUN THE AI/VISION PIPELINE ---
    # This justifies decoding the frame: we modify it before sending to the browser
    processed_frame = detect_traffic_signs(frame)
    
    # Store it for the web stream
    latest_processed_frame = processed_frame

    return "OK", 200

def generate_stream():
    global latest_processed_frame
    while True:
        # BUG FIX: No busy-waiting. Sleep if there's no new frame.
        if latest_processed_frame is None:
            time.sleep(0.05)
            continue
            
        # Re-encode the processed frame (with bounding boxes) back to JPEG
        ret, buffer = cv2.imencode('.jpg', latest_processed_frame)
        if not ret:
            time.sleep(0.05)
            continue
            
        frame_bytes = buffer.tobytes()
        
        # Yield the frame to the browser
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        
        # BUG FIX: Cap stream at ~30 FPS to prevent burning CPU
        time.sleep(0.03)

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
        <title>ESP32-CAM Vision Stream</title>
        <style>
            body { font-family: sans-serif; text-align: center; background: #111; color: #fff; padding-top: 30px; }
            img { border: 3px solid #00ffcc; border-radius: 8px; max-width: 90%; }
        </style>
    </head>
    <body>
        <h2>Live Traffic Sign Detection</h2>
        <p>Hold a red Stop sign or Speed Limit sign in front of the ESP32-CAM.</p>
        <img src="/video_feed" alt="Waiting for camera stream..." />
    </body>
    </html>
    '''

if __name__ == '__main__':
    # BUG FIX 1: threaded=True prevents Flask from blocking the ESP32 POST requests
    # BUG FIX 2: port=5000 avoids Windows/Linux admin permission errors
    app.run(host='0.0.0.0', port=5000, threaded=True)