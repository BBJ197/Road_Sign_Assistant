from flask import Flask, request, Response
import cv2
import numpy as np
import time
from PIL import Image
from transformers import ViTForImageClassification, ViTImageProcessor
import torch

app = Flask(__name__)
latest_processed_frame = None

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

# Only classify every Nth frame with a detected region, to keep things fast
FRAME_SKIP = 2
frame_counter = 0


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


def detect_traffic_signs(frame):
    global frame_counter
    frame_counter += 1
    do_classify = (frame_counter % FRAME_SKIP == 0)

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Red signs (stop, no-entry, speed limits, yield border, etc.)
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 70, 50])
    upper_red2 = np.array([180, 255, 255])
    red_mask = cv2.inRange(hsv, lower_red1, upper_red1) + cv2.inRange(hsv, lower_red2, upper_red2)

    # Blue signs (mandatory direction signs, e.g. "turn right", "ahead only")
    lower_blue = np.array([100, 70, 50])
    upper_blue = np.array([130, 255, 255])
    blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)

    mask = red_mask + blue_mask
    contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    for cnt in contours:
        if cv2.contourArea(cnt) > 400:
            x, y, w, h = cv2.boundingRect(cnt)

            label_text = "Sign"
            if do_classify:
                # Pad the crop slightly so the sign isn't cut off tight
                pad = 10
                x1, y1 = max(0, x - pad), max(0, y - pad)
                x2, y2 = min(frame.shape[1], x + w + pad), min(frame.shape[0], y + h + pad)
                crop = frame[y1:y2, x1:x2]

                if crop.size > 0:
                    label, conf = classify_crop(crop)
                    label_text = f"{label} ({conf*100:.0f}%)"

            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(frame, label_text, (x, y - 10),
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
    app.run(host='0.0.0.0', port=5000, threaded=True)