from flask import Flask, request
import cv2
import numpy as np

app = Flask(__name__)

@app.route('/', methods=['GET'])
def home():
    return "The Python Server is running! Waiting for ESP32-CAM video frames on /upload..."

@app.route('/upload', methods=['POST'])
def receive_frame():
    # Get raw JPEG bytes sent from ESP32-CAM
    img_data = request.data
    if not img_data:
        return "No image data", 400
    
    # Convert binary data to a NumPy array for OpenCV
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    
    if frame is None:
        return "Invalid image", 400

    # --- OpenCV Traffic Sign Processing Goes Here ---
    # Example: Draw text on the frame
    cv2.putText(frame, "ESP32-CAM Internet Stream", (10, 30), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    
    # Show live feed in an OpenCV window
    cv2.imshow("Traffic Sign Detection System", frame)
    
    # Press 'q' to close the window
    if cv2.waitKey(1) & 0xFF == ord('q'):
        cv2.destroyAllWindows()
        
    return "OK", 200

if __name__ == '__main__':
    # Run server locally on port 5000
    app.run(host='0.0.0.0', port=80)