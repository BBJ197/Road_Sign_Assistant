from flask import Flask, request, Response
import cv2
import numpy as np
import time
import threading
from PIL import Image
from transformers import ViTForImageClassification, ViTImageProcessor
import torch

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Shared state, protected by a lock
# ---------------------------------------------------------------------------
lock = threading.Lock()
latest_raw_frame = None          # most recent frame from the ESP32 (BGR, no overlay)
latest_label_text = "No sign detected"
last_detection_time = 0

# ---------------------------------------------------------------------------
# Load the pretrained GTSRB classifier once at startup
# ---------------------------------------------------------------------------
print("Loading GTSRB classifier...")
processor = ViTImageProcessor.from_pretrained("kelvinandreas/vit-traffic-sign-GTSRB")
model = ViTForImageClassification.from_pretrained("kelvinandreas/vit-traffic-sign-GTSRB")
model.eval()
print("Model loaded.")

# Standard GTSRB 43-class label names, in class-ID order (0-42)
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

# Minimum model confidence to trust a classification. Below this, treat it
# as "not actually a sign" (helps reject faces/skin/random red-ish objects).
CONFIDENCE_THRESHOLD = 0.6

# Shape filtering: signs are compact, fairly regular blobs (circle/triangle/
# octagon). A triangular warning sign only fills ~50% of its bounding box,
# so the threshold needs to be loose enough to allow triangles through
# while still rejecting very irregular shapes like faces.
MIN_EXTENT = 0.40         # contour area must fill at least this fraction of its bounding box
MAX_ASPECT_SKEW = 1.8     # reject boxes that are too elongated (w/h or h/w)
MIN_AREA = 800            # ignore tiny specks (raise if you get noise, lower if signs are small/far)


def classify_crop(crop_bgr):
    """Run the pretrained ViT model on a cropped sign region."""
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
    """Locate the best candidate sign region in the frame, or None."""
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

    # Clean up noise: remove small specks, close small gaps in the sign's mask
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best_cnt = None
    best_area = MIN_AREA
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area <= best_area:
            continue

        x, y, w, h = cv2.boundingRect(cnt)
        bbox_area = w * h
        if bbox_area == 0:
            continue

        extent = area / bbox_area
        aspect = max(w / h, h / w) if h > 0 and w > 0 else 999

        if extent < MIN_EXTENT or aspect > MAX_ASPECT_SKEW:
            continue

        best_area = area
        best_cnt = cnt

    if best_cnt is None:
        return None

    return cv2.boundingRect(best_cnt)


def classification_worker():
    """Runs continuously in the background: grabs the latest frame, finds
    and classifies a sign if present, updates the shared label text.
    Kept separate from the video stream so classification latency never
    blocks or slows down the live video."""
    global latest_label_text, last_detection_time

    while True:
        with lock:
            frame = latest_raw_frame.copy() if latest_raw_frame is not None else None

        if frame is None:
            time.sleep(0.05)
            continue

        bbox = find_best_sign_region(frame)

        if bbox is not None:
            x, y, w, h = bbox
            pad = int(max(w, h) * 0.15)  # proportional padding, scales with sign size
            x1, y1 = max(0, x - pad), max(0, y - pad)
            x2, y2 = min(frame.shape[1], x + w + pad), min(frame.shape[0], y + h + pad)
            crop = frame[y1:y2, x1:x2]

            if crop.size > 0:
                label, conf = classify_crop(crop)
                if conf >= CONFIDENCE_THRESHOLD:
                    with lock:
                        latest_label_text = f"{label} ({conf*100:.0f}%)"
                        last_detection_time = time.time()

        with lock:
            if time.time() - last_detection_time > LABEL_HOLD_SECONDS:
                latest_label_text = "No sign detected"

        # No sleep needed here - classify_crop() itself takes long enough
        # (CPU-bound model inference) to naturally pace this loop.


@app.route('/upload', methods=['POST'])
def receive_frame():
    global latest_raw_frame

    if not request.data:
        return "No image data", 400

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

        # Draw the label banner fresh each stream frame - stream stays fast
        # and always shows the current frame with whatever the latest known
        # label is, regardless of how long classification itself is taking.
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
    worker = threading.Thread(target=classification_worker, daemon=True)
    worker.start()
    app.run(host='0.0.0.0', port=5000, threaded=True)