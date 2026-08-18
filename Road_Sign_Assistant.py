from flask import Flask, request, Response
import cv2
import numpy as np
import time
import threading
import requests
from PIL import Image
from transformers import ViTForImageClassification, ViTImageProcessor
import torch

app = Flask(__name__)

# PUT YOUR ESP32-CAM IP HERE
ESP32_IP = "192.168.0.XXX"  
ESP32_DRIVE_URL = f"http://{ESP32_IP}/drive"

lock = threading.Lock()
latest_raw_frame = None
latest_label_text = "No sign detected"
last_detection_time = 0

print("Loading GTSRB classifier...")
processor = ViTImageProcessor.from_pretrained("kelvinandreas/vit-traffic-sign-GTSRB")
model = ViTForImageClassification.from_pretrained("kelvinandreas/vit-traffic-sign-GTSRB")
model.eval()
print("Model loaded.")

GTSRB_LABELS = [
    "Speed limit 20", "Speed limit 30", "Speed limit 50", "Speed limit 60",
    "Speed limit 70", "Speed limit 80", "End of speed limit 80", "Speed limit 100",
    "Speed limit 120", "No passing", "No passing (vehicles > 3.5t)",
    "Right-of-way at intersection", "Priority road", "Yield", "Stop",
    "No vehicles", "Vehicles > 3.5t prohibited", "No entry", "General caution",
    "Dangerous curve left", "Dangerous curve right", "Double curve",
    "Bumpy road", "Slippery road", "Road narrows right", "Road work",
    "Traffic signals", "Pedestrians", "Children crossing", "Bicycles crossing",
    "Beware of ice/snow", "Wild animals crossing", "End speed+passing limits",
    "Turn right ahead", "Turn left ahead", "Ahead only", "Go straight or right",
    "Go straight or left", "Keep right", "Keep left", "Roundabout mandatory",
    "End of no passing", "End no passing (vehicles > 3.5t)",
]

LABEL_HOLD_SECONDS = 1.5
CONFIDENCE_THRESHOLD = 0.6
MIN_EXTENT = 0.40
MAX_ASPECT_SKEW = 1.8
MIN_AREA = 800

def classify_crop(crop_bgr):
    rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb)
    inputs = processor(images=pil_img, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
        probs = torch.softmax(outputs.logits, dim=-1)[0]
        class_id = int(torch.argmax(probs))
        confidence = float(probs[class_id])
    label = GTSRB_LABELS[class_id] if class_id < len(GTSRB_LABELS) else str(class_id)
    return label, confidence

def find_best_sign_region(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 70, 50])
    upper_red2 = np.array([180, 255, 255])
    red_mask = cv2.inRange(hsv, lower_red1, upper_red1) + cv2.inRange(hsv, lower_red2, upper_red2)
    lower_blue = np.array([100, 70, 50])
    upper_blue = np.array([130, 255, 255])
    blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)
    mask = red_mask + blue_mask
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    best_cnt = None
    best_area = MIN_AREA
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area <= best_area: continue
        x, y, w, h = cv2.boundingRect(cnt)
        bbox_area = w * h
        if bbox_area == 0: continue
        extent = area / bbox_area
        aspect = max(w / h, h / w) if h > 0 and w > 0 else 999
        if extent < MIN_EXTENT or aspect > MAX_ASPECT_SKEW: continue
        best_area = area
        best_cnt = cnt

    if best_cnt is None: return None
    return cv2.boundingRect(best_cnt)

def classification_worker():
    global latest_label_text, last_detection_time
    last_speed_cmd = None  # Prevents spamming the ESP32 with the same command

    while True:
        with lock:
            frame = latest_raw_frame.copy() if latest_raw_frame is not None else None

        if frame is None:
            time.sleep(0.05)
            continue

        bbox = find_best_sign_region(frame)
        if bbox is not None:
            x, y, w, h = bbox
            pad = int(max(w, h) * 0.15)
            x1, y1 = max(0, x - pad), max(0, y - pad)
            x2, y2 = min(frame.shape[1], x + w + pad), min(frame.shape[0], y + h + pad)
            crop = frame[y1:y2, x1:x2]

            if crop.size > 0:
                label, conf = classify_crop(crop)
                if conf >= CONFIDENCE_THRESHOLD:
                    with lock:
                        latest_label_text = f"{label} ({conf*100:.0f}%)"
                        last_detection_time = time.time()
                    
                    # --- AI AUTONOMOUS SPEED OVERRIDE ---
                    speed_cmd = None
                    if label == "Speed limit 20": speed_cmd = "2"
                    elif label == "Speed limit 50": speed_cmd = "5"
                    elif label == "Speed limit 70": speed_cmd = "7"
                    elif label == "Speed limit 100": speed_cmd = "0"

                    if speed_cmd and speed_cmd != last_speed_cmd:
                        try:
                            requests.get(ESP32_DRIVE_URL, params={"cmd": speed_cmd}, timeout=1)
                            last_speed_cmd = speed_cmd
                        except requests.exceptions.RequestException:
                            pass

        with lock:
            if time.time() - last_detection_time > LABEL_HOLD_SECONDS:
                latest_label_text = "No sign detected"
                last_speed_cmd = None  # Reset so it can trigger again next time

@app.route('/upload', methods=['POST'])
def receive_frame():
    global latest_raw_frame
    if not request.data: return "No image data", 400
    np_arr = np.frombuffer(request.data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is not None:
        with lock:
            latest_raw_frame = frame
    return "OK", 200

def generate_stream():
    while True:
        with lock:
            frame = latest_raw_frame.copy() if latest_raw_frame is not None else None
            label_text = latest_label_text
        if frame is None:
            time.sleep(0.05)
            continue
        h_frame, w_frame = frame.shape[:2]
        banner_height = 40
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, h_frame - banner_height), (w_frame, h_frame), (0, 0, 0), -1)
        frame = cv2.addWeighted(overlay, 0.6, frame, 0.4, 0)
        cv2.putText(frame, label_text, (10, h_frame - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            time.sleep(0.05)
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        time.sleep(0.03)

@app.route('/video_feed')
def video_feed():
    return Response(generate_stream(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/drive/<cmd>')
def drive(cmd):
    cmd = cmd.upper()
    if cmd not in ('F', 'B', 'L', 'R', 'S'):
        return "Invalid command", 400
    try:
        r = requests.get(ESP32_DRIVE_URL, params={"cmd": cmd}, timeout=2)
        return f"Sent {cmd}, ESP32 responded {r.status_code}", 200
    except requests.exceptions.RequestException as e:
        return f"Failed to reach ESP32: {e}", 502

@app.route('/')
def home():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Road Sign Assistant + RC Control</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body { background:#111; color:#fff; text-align:center; padding-top:20px; font-family:sans-serif; }
            img { border:3px solid #00ffcc; border-radius:8px; max-width:95%; }
            .pad { display:grid; grid-template-columns:70px 70px 70px; grid-template-rows:70px 70px 70px;
                   gap:8px; justify-content:center; margin:25px auto; }
            .pad button { font-size:1.5em; border-radius:10px; border:none; background:#00ffcc;
                          color:#111; touch-action: manipulation; user-select:none; }
            .pad button:active { background:#00cca3; }
            #fwd { grid-column:2; grid-row:1; }
            #left { grid-column:1; grid-row:2; }
            #stop { grid-column:2; grid-row:2; background:#ff4444; }
            #right { grid-column:3; grid-row:2; }
            #back { grid-column:2; grid-row:3; }
        </style>
    </head>
    <body>
        <h2>Road Sign Assistant</h2>
        <img src="/video_feed" />
        <div class="pad">
            <button id="fwd">&uarr;</button>
            <button id="left">&larr;</button>
            <button id="stop">&#9632;</button>
            <button id="right">&rarr;</button>
            <button id="back">&darr;</button>
        </div>
        <script>
            function sendCmd(c) { fetch('/drive/' + c).catch(() => {}); }
            function bindHold(id, cmd) {
                const el = document.getElementById(id);
                el.addEventListener('touchstart', e => { e.preventDefault(); sendCmd(cmd); });
                el.addEventListener('touchend',   e => { e.preventDefault(); sendCmd('S'); });
                el.addEventListener('mousedown',  () => sendCmd(cmd));
                el.addEventListener('mouseup',    () => sendCmd('S'));
                el.addEventListener('mouseleave', () => sendCmd('S'));
            }
            bindHold('fwd', 'F'); bindHold('back', 'B'); bindHold('left', 'L'); bindHold('right', 'R');
            document.getElementById('stop').addEventListener('click', () => sendCmd('S'));
        </script>
    </body>
    </html>
    '''

if __name__ == '__main__':
    worker = threading.Thread(target=classification_worker, daemon=True)
    worker.start()
    app.run(host='0.0.0.0', port=5000, threaded=True)