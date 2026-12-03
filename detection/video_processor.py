"""
Video processing utilities for cheating detection.
"""

import cv2
import os
import threading
import queue
from django.conf import settings


class VideoProcessor:
    """Process video files for cheating detection."""
    
    def __init__(self, video_path):
        self.video_path = video_path
        self.cap = cv2.VideoCapture(video_path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.duration = self.frame_count / self.fps if self.fps > 0 else 0
    
    def get_frames(self, skip_frames=0):
        """
        Generator that yields frames from the video.
        
        Args:
            skip_frames: Number of frames to skip between processed frames
        """
        frame_number = 0
        
        while self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            
            if skip_frames == 0 or frame_number % (skip_frames + 1) == 0:
                yield frame, frame_number
            
            frame_number += 1
        
        self.cap.release()
    
    def generate_thumbnail(self, output_path):
        """Generate a thumbnail from the video."""
        cap = cv2.VideoCapture(self.video_path)
        
        # Go to middle of video
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, total_frames // 2)
        
        ret, frame = cap.read()
        cap.release()
        
        if ret:
            # Resize to thumbnail size
            thumbnail = cv2.resize(frame, (320, 180))
            cv2.imwrite(output_path, thumbnail)
            return True
        
        return False
    
    def save_processed_video(self, frames, output_path, fps=None):
        """Save processed frames as a video with browser-compatible encoding."""
        if not frames:
            return False
        
        fps = fps or self.fps
        height, width = frames[0].shape[:2]
        
        # Try different codecs for browser compatibility
        # H.264 is the most widely supported codec in browsers
        codecs_to_try = [
            ('avc1', '.mp4'),  # H.264 - best browser support
            ('H264', '.mp4'),  # Alternative H.264
            ('XVID', '.avi'),  # Fallback
            ('mp4v', '.mp4'),  # Last resort
        ]
        
        out = None
        for codec, ext in codecs_to_try:
            try:
                fourcc = cv2.VideoWriter_fourcc(*codec)
                # Adjust output path extension if needed
                test_path = output_path.rsplit('.', 1)[0] + ext
                out = cv2.VideoWriter(test_path, fourcc, fps, (width, height))
                if out.isOpened():
                    output_path = test_path
                    break
                out.release()
                out = None
            except:
                continue
        
        if out is None or not out.isOpened():
            # Ultimate fallback
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        for frame in frames:
            out.write(frame)
        
        out.release()
        return True, output_path  # Return the actual output path used
    
    def __del__(self):
        if hasattr(self, 'cap') and self.cap.isOpened():
            self.cap.release()


class WebcamProcessor:
    """Handle webcam stream for live detection."""
    
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None
        self.is_running = False
        self.frame_queue = queue.Queue(maxsize=2)
        self.thread = None
    
    def start(self):
        """Start the webcam capture."""
        self.cap = cv2.VideoCapture(self.camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        if not self.cap.isOpened():
            return False
        
        self.is_running = True
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
        
        return True
    
    def _capture_loop(self):
        """Background thread for capturing frames."""
        while self.is_running:
            ret, frame = self.cap.read()
            if ret:
                # Replace old frame if queue is full
                if self.frame_queue.full():
                    try:
                        self.frame_queue.get_nowait()
                    except queue.Empty:
                        pass
                self.frame_queue.put(frame)
    
    def get_frame(self):
        """Get the latest frame from the webcam."""
        try:
            return self.frame_queue.get(timeout=1.0)
        except queue.Empty:
            return None
    
    def stop(self):
        """Stop the webcam capture."""
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        if self.cap:
            self.cap.release()
    
    def __del__(self):
        self.stop()


def ensure_media_dirs():
    """Ensure media directories exist."""
    dirs = [
        os.path.join(settings.MEDIA_ROOT, 'videos'),
        os.path.join(settings.MEDIA_ROOT, 'processed'),
        os.path.join(settings.MEDIA_ROOT, 'thumbnails'),
        os.path.join(settings.MEDIA_ROOT, 'screenshots'),
    ]
    
    for dir_path in dirs:
        os.makedirs(dir_path, exist_ok=True)
