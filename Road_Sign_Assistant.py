"""
ESP32-CAM receiver server.

- Receives JPEG frames posted to /upload
- Streams the latest frame to a browser at /video_feed
- If a TFLite model is present (MODEL_PATH), runs inference on every
  incoming frame and exposes the latest prediction at /prediction

Run with:
    python3 server.py

Then point ngrok at this port, e.g.:
    ngrok http 5000
"""

import time
import threading

import cv2
import numpy as np
from flask import Flask, request, Response, jsonify

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Shared state (protected by a lock since Flask's dev server is multithreaded)
# ---------------------------------------------------------------------------
lock = threading.Lock()
latest_frame_bytes = None      # raw JPEG bytes, as received from the ESP32
latest_prediction = {"class": None, "confidence": 0.0}

# ---------------------------------------------------------------------------
# Optional TFLite model
# Set MODEL_PATH to a real .tflite file to enable inference.
# Leave as None to just run the server as a plain video relay.
# ---------------------------------------------------------------------------
MODEL_PATH = None  # e.g. "gtsrb_model.tflite"
INPUT_SIZE = (32, 32)  # match your model's expected input dimensions
LABELS = []  # e.g. ["stop", "50", "left", ...] in the order the model outputs them

interpreter = None
input_details = None
output_details = None

if MODEL_PATH:
    import tensorflow as tf
    interpreter = tf.lite.Interpreter(model_path=MODEL_PATH)
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    print(f"Loaded model: {MODEL_PATH}")


def run_inference(frame):
    """Run the TFLite model on a single BGR frame (numpy array)."""
    global latest_prediction

    resized = cv2.resize(frame, INPUT_SIZE)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    input_data = np.expand_dims(rgb.astype(np.float32) / 255.0, axis=0)

    interpreter.set_tensor(input_details[0]["index"], input_data)
    interpreter.invoke()
    output = interpreter.get_tensor(output_details[0]["index"])[0]

    class_id = int(np.argmax(output))
    confidence = float(np.max(output))
    label = LABELS[class_id] if class_id < len(LABELS) else str(class_id)

    with lock:
        latest_prediction = {"class": label, "confidence": confidence}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/upload", methods=["POST"])
def receive_frame():
    global latest_frame_bytes

    img_data = request.data
    if not img_data:
        return "No image data", 400

    # Quick validity check without a full decode/re-encode round trip
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return "Invalid image", 400

    with lock:
        latest_frame_bytes = img_data  # store raw bytes, no re-encoding needed

    if interpreter is not None:
        run_inference(frame)

    return "OK", 200


def generate_stream():
    while True:
        with lock:
            frame_bytes = latest_frame_bytes

        if frame_bytes is None:
            time.sleep(0.05)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
        )
        time.sleep(0.03)  # cap streaming rate


@app.route("/video_feed")
def video_feed():
    return Response(
        generate_stream(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/prediction")
def prediction():
    with lock:
        return jsonify(latest_prediction)


@app.route("/")
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>ESP32-CAM Live Video Stream</title>
        <style>
            body { font-family: sans-serif; text-align: center; background: #111; color: #fff; padding-top: 30px; }
            img { border: 3px solid #00ffcc; border-radius: 8px; max-width: 90%; }
            #pred { margin-top: 15px; font-size: 1.2em; }
        </style>
    </head>
    <body>
        <h2>ESP32-CAM Live Stream</h2>
        <img src="/video_feed" alt="Waiting for camera stream..." />
        <div id="pred">Prediction: --</div>
        <script>
            async function pollPrediction() {
                try {
                    const res = await fetch('/prediction');
                    const data = await res.json();
                    document.getElementById('pred').innerText =
                        `Prediction: ${data.class ?? '--'} (${(data.confidence * 100).toFixed(1)}%)`;
                } catch (e) { /* ignore transient errors */ }
                setTimeout(pollPrediction, 500);
            }
            pollPrediction();
        </script>
    </body>
    </html>
    """


if __name__ == "__main__":
    # Port 80 requires root/admin on most systems - use 5000 and let
    # ngrok expose it publicly (ngrok http 5000).
    app.run(host="0.0.0.0", port=5000, threaded=True)