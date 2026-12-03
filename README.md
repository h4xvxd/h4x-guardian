# h4x guardian - Classroom Cheating Detection

AI-powered classroom cheating detection system using YOLOv8 for real-time monitoring.

Based on [Exam_Guardian (CheatGuard AI)](https://github.com/uyhaziqqqQ/Exam_Guardian) by [uyhaziqqqQ](https://github.com/uyhaziqqqQ), under the MIT License.

## 🎯 Features

- **📱 Phone Detection** - Detects mobile phone usage using YOLOv8
- **🪑 Posture Analysis** - Monitors body posture via pose estimation
- **🚶 Position Tracking** - Tracks if students leave their seats
- **📄 Document Passing** - Detects hand-to-hand document exchange

## 🛠 Tech Stack

- **Backend**: Django 5.0
- **AI/ML**: YOLOv8, YOLOv8-Pose (Ultralytics)
- **Video Processing**: OpenCV
- **Frontend**: HTML5, CSS3 (Glassmorphism), JavaScript
- **Visualization**: Chart.js, Three.js

## 🚀 Quick Start

```bash
# Clone and navigate
cd h4x-guardian

# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Start server
python manage.py runserver 8000
```

Open: **http://127.0.0.1:8000/**

## 📦 Requirements

```
Django==5.0
ultralytics>=8.0.0
opencv-python>=4.8.0
numpy>=1.24.0
Pillow>=10.0.0
```

## 🎨 Screenshots

### Dashboard
Beautiful glassmorphism design with Three.js animated background, statistics cards, and Chart.js visualizations.

### Video Upload
Drag-and-drop video upload with progress tracking and automatic analysis.

### Live Detection
Real-time webcam-based detection with instant alerts and live statistics.

## 📁 Project Structure

```
├── cheating_detector/    # Django settings
├── detection/            # Main app (views, models, AI engine)
├── templates/            # HTML templates with Three.js
├── static/               # CSS & JavaScript
└── media/                # Uploaded videos & processed output
```

## 🔧 Configuration

Detection thresholds can be adjusted in `cheating_detector/settings.py`:

```python
DETECTION_SETTINGS = {
    'CONFIDENCE_THRESHOLD': 0.5,
    'POSE_CONFIDENCE': 0.6,
    'POSITION_THRESHOLD': 100,
    'HAND_PROXIMITY_THRESHOLD': 80,
    'POSTURE_ANGLE_THRESHOLD': 30,
}
```

## 📝 License

MIT License
