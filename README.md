
# Road Sign Assistant

An AI-powered road sign recognition system using ESP32-CAM, computer vision and deep learning. The system processes live camera footage and recognizes 43 types of traffic signs using a Vision Transformer (ViT) model.

## Features

- Real-time video streaming from ESP32-CAM.
- Recognition of 43 traffic sign classes.
- Road sign detection using OpenCV.
- Classification using a pretrained ViT model.
- Live display of detected signs and confidence scores.
- Multithreaded image processing.

## Tech Stack

<p>
  <img src="https://skillicons.dev/icons?i=python,flask,opencv,pytorch,arduino" />
</p>

## Hardware

- ESP32-CAM
- Computer for AI processing
- Wi-Fi connection

## Installation

```bash
git clone https://github.com/BBJ197/Road_Sign_Assistant.git
cd Road_Sign_Assistant
pip install flask opencv-python numpy pillow transformers torch
```

## How to Run

```bash
python Road_Sign_Assistant.py
```

Configure the ESP32-CAM to send images to the Flask server's `/upload` endpoint.

Open `http://localhost:5000` to view the live stream.

## Project Objective

To explore the application of artificial intelligence and computer vision in Advanced Driver Assistance Systems (ADAS).
