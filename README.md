# Smart AI RC Car with Traffic Sign Recognition

This project combines Computer Vision (AI) and Wi-Fi remote control to create a smart RC car. It streams live video from an ESP32-CAM to a PC, where a Hugging Face Vision Transformer (ViT) model detects and reads traffic signs in real-time. Simultaneously, you can drive the car from your phone's web browser using an interactive on-screen D-pad.

## Features

- **Real-Time Video Streaming:** ESP32-CAM streams MJPEG frames over a local Wi-Fi hotspot with zero internet lag.
- **AI Traffic Sign Detection:** Uses OpenCV color filtering combined with a Hugging Face ViT model trained on the GTSRB dataset to instantly classify 43 different traffic signs, including speed limits, Stop, and Yield.
- **Web UI Control:** Drive the car using a custom web-based remote control accessible from any smartphone on the same network.
- **Edge-to-Server Architecture:** The heavy AI processing is done on the PC, while the ESP32 acts as the eyes (camera) and the Arduino Uno acts as the muscles (motor control).

## Hardware Requirements

- ESP32-CAM with OV2640 camera module
- Arduino Uno
- L298N motor driver (or similar)
- DC motors and chassis
- Batteries to power the Arduino/motors and ESP32-CAM
- Jumper wires

## Wiring Connections

### 1. ESP32-CAM to Arduino Uno — Serial Communication

The ESP32 relays driving commands to the Arduino Uno over a single serial wire.

| ESP32-CAM | Arduino Uno |
|---|---|
| GPIO 15 (TX) | Pin 10 (RX) |
| GND | GND |

**CRITICAL:** The ESP32-CAM and Arduino Uno must share a common ground.

### 2. Arduino Uno to L298N Motor Driver

| Arduino Uno | L298N |
|---|---|
| Pin 5 | ENA — Left Motor Speed |
| Pin 6 | IN1 — Left Motor Direction |
| Pin 7 | IN2 — Left Motor Direction |
| Pin 9 | ENB — Right Motor Speed |
| Pin 8 | IN3 — Right Motor Direction |
| Pin 4 | IN4 — Right Motor Direction |

## Software Setup & Installation

### Step 1: Set Up the Local Hotspot

For zero-lag performance, this project runs on a local Windows Mobile Hotspot.

1. Turn on **Mobile Hotspot** on your Windows PC.
2. Open Command Prompt.
3. Run:

```bash
ipconfig
```

4. Find your PC's IPv4 address under the Hotspot adapter. It is usually:

```text
192.168.137.1
```

### Step 2: Flash the Arduino Uno

1. Open `Uno_Motor_Control.ino` in the Arduino IDE.
2. Connect the Arduino Uno via USB.
3. Select the correct COM port.
4. Click **Upload**.

### Step 3: Flash the ESP32-CAM

1. Open `ESP32_CAM_Relay.ino`.
2. Update the Wi-Fi credentials (`ssid` and `password`).
3. Update `serverUrl` with your PC's IP address from Step 1.

Example:

```cpp
const char* serverUrl = "http://192.168.137.1:5000/upload";
```

4. Upload the sketch to the ESP32-CAM.
5. Open the Serial Monitor at **115200 baud**.
6. Press the Reset button on the ESP32-CAM.
7. Copy the ESP32-CAM's IP address when it connects to Wi-Fi.

### Step 4: Set Up the Python Server

Install the required Python AI and web libraries:

```bash
pip install flask opencv-python numpy requests transformers torch torchvision pillow
```

Open `Road_Sign_Assistant.py`.

Update the `ESP32_IP` variable on line 16 with the IP address copied from the ESP32-CAM.

Example:

```python
ESP32_IP = "192.168.137.56"
```

## How to Run the Project

### 1. Start the AI Server

Run the Python script on your PC:

```bash
python Road_Sign_Assistant.py
```

> **Note:** The first time you run the project, it may take a minute or two to download the approximately 300 MB AI model from Hugging Face.

### 2. Power Up the Car

Turn on the battery power for the Arduino Uno and ESP32-CAM.

### 3. Open the Remote Control

1. Connect your smartphone to your PC's Wi-Fi hotspot.
2. Open a web browser on the smartphone.
3. Navigate to your PC's IP address on port `5000`:

```text
http://192.168.137.1:5000
```

### 4. Drive!

You should see the live AI-processed video feed on your smartphone.

- Press and hold the on-screen arrows to drive the car.
- Hold a red or blue traffic sign in front of the camera.
- The PC will process the camera image and classify the traffic sign in real time.

## Troubleshooting

### The car spins in circles when I press Forward

DC motors do not have a fixed polarity. Swap the `IN1/IN2` wires for the left motor or the `IN3/IN4` wires for the right motor on the L298N driver.

### The video works, but the car will not move

Check the following:

1. Make sure `ESP32_IP` in the Python script exactly matches the IP address assigned to the ESP32-CAM.
2. Make sure the ESP32-CAM and Arduino Uno share a common GND.
3. Check that the serial connection from ESP32 GPIO 15 (TX) to Arduino Uno Pin 10 (RX) is secure.
4. Verify that the Arduino Uno motor-control sketch was uploaded successfully.

### The AI text is flickering

Ensure the environment is well-lit. The AI pipeline relies on OpenCV HSV color filtering to detect the red/blue borders of traffic signs before cropping them for the neural network.

## Architecture

The project follows an **edge-to-server architecture**:

```text
                    Wi-Fi Hotspot
                         |
          +--------------+--------------+
          |                             |
      Smartphone                    ESP32-CAM
     Web Browser                  Live Camera
          |                             |
          |                         Wi-Fi Stream
          |                             |
          +-------------> PC <----------+
                         |
                  Python Flask Server
                         |
              OpenCV + Hugging Face ViT
                         |
               Traffic Sign Recognition
                         |
                   Control Commands
                         |
                     ESP32-CAM
                         |
                    Serial TX
                         |
                  Arduino Uno
                         |
                    L298N Driver
                         |
                    DC Motors
```

## Traffic Sign Recognition

The computer-vision pipeline uses:

1. **ESP32-CAM** to capture live video.
2. **OpenCV HSV filtering** to identify likely red/blue traffic-sign regions.
3. **Image cropping** to isolate the detected sign.
4. **Hugging Face Vision Transformer (ViT)** to classify the cropped sign.
5. **GTSRB-trained model** to recognize up to 43 traffic-sign classes.
6. **Flask web interface** to display the processed video and control the RC car.

## Project Summary

The Smart AI RC Car demonstrates how embedded systems, computer vision, machine learning, wireless communication, and web technologies can work together in one practical robotics project.

The ESP32-CAM provides vision and Wi-Fi communication, the PC performs computationally intensive AI inference, and the Arduino Uno controls the motors through the L298N driver. This separation allows inexpensive microcontrollers to work together with a more powerful computer to create an intelligent robotic vehicle.
