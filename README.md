# Jetson Orin ArduCam Detections

![Jetson](https://img.shields.io/badge/NVIDIA-Jetson-76B900?style=for-the-badge&logo=nvidia)
![Python](https://img.shields.io/badge/Python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![OpenCV](https://img.shields.io/badge/opencv-%23white.svg?style=for-the-badge&logo=opencv&logoColor=white)
![YOLO](https://img.shields.io/badge/YOLO-00FFFF?style=for-the-badge&logo=YOLO&logoColor=black)

Remote control & production-grade live video streaming with runtime-togglable face, motion, and YOLO object detection — built for NVIDIA Jetson Orin + ArduCam 12MP.

```
pip install -r requirements.txt
cp .env.example .env          # Set JETSON_HOST, JETSON_USER, JETSON_PASSWORD
python3 remote-connections/connect_jetson.py
```

---

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/krsatyam36/jetsonorin-arducam-detections.git
cd jetsonorin-arducam-detections
pip install -r requirements.txt

# 2. Configure your Jetson connection
cp .env.example .env
# Edit .env with your Jetson's IP, username, and password

# 3. Connect and control
python3 remote-connections/connect_jetson.py
```

The script opens an SSH terminal window and an interactive remote shell:

```
jetson> status         # Show board info, stream status, running processes
jetson> stream         # Start/restart the MJPEG stream server
jetson> detect         # Capture a test frame from the ArduCam
jetson> ls             # List files on the Jetson
jetson> <any command>  # Run any shell command remotely
jetson> exit           # Disconnect
```

---

## Stream Server

When the stream is running, open `http://<JETSON_IP>:5000` in a browser.

| Route | Description |
|-------|-------------|
| `GET /` | Web UI with live MJPEG stream, status bar, FPS chart |
| `GET /video_feed` | MJPEG stream (`multipart/x-mixed-replace`) |
| `GET /snapshot` | Latest frame as JPEG download |
| `GET /status` | JSON: FPS, detector toggles, detection counts |
| `GET /health` | Health check |
| `GET /uptime` | Server uptime in seconds |
| `GET /toggle/<face/motion/human/all>` | Toggle detectors at runtime |
| `GET /confidence/<up/down>` | Adjust confidence threshold (±0.05) |
| `GET /fps/<15/30/60>` | Set target FPS |

### Keyboard Shortcuts (on the Web UI)

| Key | Action |
|-----|--------|
| `F` | Toggle face detection |
| `M` | Toggle motion detection |
| `H` | Toggle human (YOLO) detection |
| `S` | Download snapshot |
| `+` / `-` | Raise / lower confidence threshold |
| `A` | Toggle all detectors on/off |
| `T` | Toggle dark/light theme |
| `1` / `2` / `3` | Set target FPS to 60 / 30 / 15 |

---

## Detection Engine Architecture

```
                    +------------------+
                    | DetectionEngine  |
                    +------------------+
                    | enable_yolo      |
                    | enable_face      |
                    | enable_motion    |
                    +--------+---------+
                             │
               ┌─────────────┼─────────────┐
               ▼             ▼             ▼
         +----------+  +----------+  +-------------+
         | YOLO     |  | Face     |  | Motion      |
         | Backend  |  | Detector |  | Detector    |
         +----------+  +----------+  +-------------+
         | detect() |  | detect() |  | detect()    |
         +----------+  +----------+  +-------------+
```

All three detectors initialise at startup but default to **OFF**. Toggle them at runtime from the web UI or keyboard without restarting.

### YOLO Backends (Strategy Pattern)

| Backend | Framework | Device | Use Case |
|---------|-----------|--------|----------|
| `UltralyticsBackend` | PyTorch (ultralytics) | CPU/CUDA | Dev & rapid prototyping |
| `ONNXBackend` | onnxruntime-gpu | CUDA/GPU | Cross-platform deployment |
| `TensorRTBackend` | TensorRT + PyCUDA | Jetson GPU | Max throughput on Jetson |

### Face Detector

| Method | Backend |
|--------|---------|
| `haar` | Haar cascade (CPU, lightweight) |
| `dnn`  | OpenCV SSD (GPU, accurate) |

Models auto-download on first use.

### Motion Detector

| Method | Description |
|--------|-------------|
| `mog2` | Adaptive Gaussian mixture (OpenCV) |
| `knn`  | K-nearest neighbours background subtraction |
| `frame_diff` | Frame differencing (cheapest, no background model) |

Motion detection runs every **3rd frame** to preserve FPS.

---

## Project Structure

```
jetsonorin-arducam-detections/
├── remote-connections/
│   ├── connect_jetson.py      ← ENTRY POINT: run this on your laptop
│   └── __init__.py
├── src/
│   ├── stream.py              ← Flask MJPEG stream server (runs on Jetson)
│   ├── __main__.py
│   ├── __init__.py
│   └── detection/
│       ├── detector.py        ← DetectionEngine orcherstrator
│       ├── yolo_backend.py    ← Ultralytics/ONNX/TensorRT backends
│       ├── face_detector.py   ← Haar/DNN face detection
│       └── motion_detector.py ← MOG2/KNN/Frame-diff motion detection
├── tests/
│   └── test_api.py
├── .env.example               ← Template — copy to .env and fill credentials
├── .gitignore                 ← .env is excluded from version control
├── pyproject.toml
├── requirements.txt
├── Makefile
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Configuration

Copy `.env.example` to `.env` and set:

```env
# SSH connection for remote-connections/connect_jetson.py
JETSON_HOST=192.168.1.9
JETSON_PORT=22
JETSON_USER=jetson1
JETSON_PASSWORD=your_password

# Stream server defaults (used when running stream.py directly)
CAMERA_DEVICE=/dev/video0
FRAME_WIDTH=1920
FRAME_HEIGHT=1080
FRAME_RATE=30
YOLO_MODEL=yolo11n.pt
CONFIDENCE_THRESHOLD=0.5
```

---

## Development

```bash
make install    # pip install -r requirements.txt
make run        # python3 src/stream.py
make lint       # ruff check
make test       # pytest -v
make format     # ruff format
make clean      # pycache + coverage cleanup
docker compose up --build  # Docker deployment (requires nvidia-ctk)
```

---

## Requirements

- **Laptop:** Python 3.10+, `paramiko` for SSH control
- **Jetson:** NVIDIA JetPack 6 (L4T r36.3+), Python 3.10+, Flask, OpenCV, Ultralytics/ONNX/TensorRT
- **Camera:** ArduCam 12MP USB camera (or any UVC-compatible USB camera)

---

## License

MIT
