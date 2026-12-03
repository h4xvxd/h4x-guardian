"""
AI Detection Engine for Classroom Cheating Detection
Uses YOLOv8 for object detection and YOLOv8-Pose for pose estimation.
"""

import cv2
import numpy as np
from ultralytics import YOLO
from django.conf import settings
import math
from collections import defaultdict


class CheatingDetector:
    """
    Main detector class that uses YOLOv8 for detecting cheating behaviors:
    - Phone usage (object detection)
    - Wrong posture (pose estimation)
    - Leaving position (tracking)
    - Document passing (proximity detection)
    """
    
    def __init__(self):
        # Load YOLOv8 models
        self.object_model = YOLO('yolov8n.pt')  # Object detection
        self.pose_model = YOLO('yolov8n-pose.pt')  # Pose estimation
        
        # Detection settings
        self.settings = getattr(settings, 'DETECTION_SETTINGS', {})
        self.confidence_threshold = self.settings.get('CONFIDENCE_THRESHOLD', 0.5)
        self.pose_confidence = self.settings.get('POSE_CONFIDENCE', 0.6)
        self.position_threshold = self.settings.get('POSITION_THRESHOLD', 100)
        self.hand_proximity_threshold = self.settings.get('HAND_PROXIMITY_THRESHOLD', 80)
        self.posture_angle_threshold = self.settings.get('POSTURE_ANGLE_THRESHOLD', 30)
        
        # COCO class IDs
        self.PHONE_CLASS_ID = 67  # cell phone in COCO dataset
        self.PERSON_CLASS_ID = 0  # person in COCO dataset
        
        # Tracking data
        self.person_positions = defaultdict(list)  # Track person positions over time
        self.initial_positions = {}  # Store initial positions for each person
        
        # Detection colors
        self.colors = {
            'phone': (0, 0, 255),      # Red
            'posture': (0, 165, 255),  # Orange
            'position': (255, 0, 255),  # Magenta
            'document': (0, 255, 255),  # Yellow
            'normal': (0, 255, 0),      # Green
        }
    
    def detect_frame(self, frame, frame_number=0):
        """
        Process a single frame and detect all cheating behaviors.
        
        Returns:
            dict: Detection results with annotated frame
        """
        detections = []
        annotated_frame = frame.copy()
        
        # Run object detection
        object_results = self.object_model(frame, verbose=False, conf=self.confidence_threshold)
        
        # Run pose estimation
        pose_results = self.pose_model(frame, verbose=False, conf=self.pose_confidence)
        
        # Detect phones
        phone_detections = self._detect_phones(object_results, frame_number)
        detections.extend(phone_detections)
        
        # Analyze poses for posture and position
        pose_detections = self._analyze_poses(pose_results, frame_number, frame.shape)
        detections.extend(pose_detections)
        
        # Detect document passing (hand proximity between people)
        document_detections = self._detect_document_passing(pose_results, frame_number)
        detections.extend(document_detections)
        
        # Draw annotations on frame
        annotated_frame = self._annotate_frame(annotated_frame, object_results, pose_results, detections)
        
        return {
            'detections': detections,
            'annotated_frame': annotated_frame,
            'frame_number': frame_number
        }
    
    def _detect_phones(self, results, frame_number):
        """Detect cell phones in the frame."""
        detections = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for i, box in enumerate(boxes):
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                
                if cls == self.PHONE_CLASS_ID and conf >= self.confidence_threshold:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    
                    detections.append({
                        'type': 'phone',
                        'confidence': conf,
                        'frame_number': frame_number,
                        'bbox': {
                            'x': x1,
                            'y': y1,
                            'width': x2 - x1,
                            'height': y2 - y1
                        }
                    })
        
        return detections
    
    def _analyze_poses(self, results, frame_number, frame_shape):
        """Analyze poses for wrong posture and position changes."""
        detections = []
        height, width = frame_shape[:2]
        
        for result in results:
            keypoints = result.keypoints
            boxes = result.boxes
            
            if keypoints is None or boxes is None:
                continue
            
            for idx, (kp, box) in enumerate(zip(keypoints, boxes)):
                person_id = f"person_{idx}"
                kp_data = kp.data[0].cpu().numpy() if hasattr(kp.data[0], 'cpu') else kp.data[0]
                
                # Get bounding box center
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2
                
                # Check posture
                posture_detection = self._check_posture(kp_data, frame_number, person_id)
                if posture_detection:
                    posture_detection['bbox'] = {
                        'x': x1, 'y': y1,
                        'width': x2 - x1, 'height': y2 - y1
                    }
                    detections.append(posture_detection)
                
                # Check position change (pass bbox height for dynamic threshold)
                bbox_height = y2 - y1
                position_detection = self._check_position(center_x, center_y, frame_number, person_id, bbox_height)
                if position_detection:
                    position_detection['bbox'] = {
                        'x': x1, 'y': y1,
                        'width': x2 - x1, 'height': y2 - y1
                    }
                    detections.append(position_detection)
        
        return detections
    
    def _check_posture(self, keypoints, frame_number, person_id):
        """
        Check if person has wrong posture.
        Keypoints indices (COCO format):
        0: nose, 1: left_eye, 2: right_eye, 3: left_ear, 4: right_ear
        5: left_shoulder, 6: right_shoulder, 7: left_elbow, 8: right_elbow
        9: left_wrist, 10: right_wrist, 11: left_hip, 12: right_hip
        """
        try:
            # Get shoulder and nose points
            nose = keypoints[0][:2]
            left_shoulder = keypoints[5][:2]
            right_shoulder = keypoints[6][:2]
            
            # Check if keypoints are valid
            if any(p[0] == 0 and p[1] == 0 for p in [nose, left_shoulder, right_shoulder]):
                return None
            
            # Calculate shoulder midpoint
            shoulder_mid = [(left_shoulder[0] + right_shoulder[0]) / 2,
                          (left_shoulder[1] + right_shoulder[1]) / 2]
            
            # Calculate head tilt angle
            dx = nose[0] - shoulder_mid[0]
            dy = nose[1] - shoulder_mid[1]
            
            # Calculate angle from vertical
            angle = abs(math.degrees(math.atan2(dx, -dy)))
            
            # Check shoulder tilt
            shoulder_dy = abs(left_shoulder[1] - right_shoulder[1])
            shoulder_dx = abs(left_shoulder[0] - right_shoulder[0])
            shoulder_angle = math.degrees(math.atan2(shoulder_dy, shoulder_dx)) if shoulder_dx > 0 else 0
            
            # Detect wrong posture
            if angle > self.posture_angle_threshold or shoulder_angle > 20:
                return {
                    'type': 'posture',
                    'confidence': min(0.95, 0.5 + (angle / 90) * 0.5),
                    'frame_number': frame_number,
                    'details': f'Head tilt: {angle:.1f}°, Shoulder tilt: {shoulder_angle:.1f}°'
                }
        except (IndexError, TypeError):
            pass
        
        return None
    
    def _check_position(self, center_x, center_y, frame_number, person_id, bbox_height=0):
        """
        Check if person has left their initial position.
        Improved algorithm:
        - Uses higher threshold based on person's bounding box size
        - Requires sustained movement over multiple frames
        - Ignores small movements that are normal for sitting
        - Detects if person is standing (significant Y-axis change)
        """
        current_pos = (center_x, center_y)
        
        # Store position history with frame number
        self.person_positions[person_id].append({
            'pos': current_pos,
            'frame': frame_number,
            'bbox_h': bbox_height
        })
        
        # Keep only last 60 frames of history
        if len(self.person_positions[person_id]) > 60:
            self.person_positions[person_id] = self.person_positions[person_id][-60:]
        
        # Need at least 20 frames to establish baseline
        if len(self.person_positions[person_id]) < 20:
            return None
        
        # Set initial position if not set
        if person_id not in self.initial_positions:
            # Use average of first 15 positions as baseline
            first_positions = self.person_positions[person_id][:15]
            avg_x = sum(p['pos'][0] for p in first_positions) / len(first_positions)
            avg_y = sum(p['pos'][1] for p in first_positions) / len(first_positions)
            avg_h = sum(p['bbox_h'] for p in first_positions) / len(first_positions)
            self.initial_positions[person_id] = {
                'pos': (avg_x, avg_y),
                'bbox_h': avg_h
            }
            return None
        
        initial = self.initial_positions[person_id]
        initial_pos = initial['pos']
        initial_h = initial.get('bbox_h', 100)
        
        # Dynamic threshold based on person's size (larger people = more movement allowed)
        # Use 40% of person height as minimum movement threshold
        dynamic_threshold = max(self.position_threshold, initial_h * 0.4)
        
        # Calculate distance from initial position
        distance = math.sqrt((center_x - initial_pos[0])**2 + (center_y - initial_pos[1])**2)
        
        # Check for significant Y-axis movement (standing up detection)
        y_movement = abs(center_y - initial_pos[1])
        is_standing = y_movement > (initial_h * 0.3)  # Moved more than 30% of body height vertically
        
        # Check if movement is sustained (not just temporary noise)
        recent_positions = self.person_positions[person_id][-10:]
        sustained_movement = 0
        for pos_data in recent_positions:
            pos = pos_data['pos']
            dist_from_initial = math.sqrt((pos[0] - initial_pos[0])**2 + (pos[1] - initial_pos[1])**2)
            if dist_from_initial > dynamic_threshold * 0.7:
                sustained_movement += 1
        
        # Only trigger if movement is sustained for at least 7 out of 10 recent frames
        if distance > dynamic_threshold and sustained_movement >= 7:
            reason = "Standing up" if is_standing else "Moved from seat"
            return {
                'type': 'position',
                'confidence': min(0.95, 0.5 + (distance / (dynamic_threshold * 2)) * 0.4),
                'frame_number': frame_number,
                'details': f'{reason}: moved {distance:.0f}px from initial position'
            }
        
        return None
    
    def _detect_document_passing(self, results, frame_number):
        """Detect document passing by analyzing hand proximity between people."""
        detections = []
        hand_positions = []
        
        for result in results:
            keypoints = result.keypoints
            boxes = result.boxes
            
            if keypoints is None or boxes is None:
                continue
            
            for idx, (kp, box) in enumerate(zip(keypoints, boxes)):
                kp_data = kp.data[0].cpu().numpy() if hasattr(kp.data[0], 'cpu') else kp.data[0]
                
                try:
                    # Get wrist positions (indices 9 and 10)
                    left_wrist = kp_data[9][:2]
                    right_wrist = kp_data[10][:2]
                    
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    
                    # Store valid wrist positions
                    if left_wrist[0] > 0 and left_wrist[1] > 0:
                        hand_positions.append({
                            'person_id': idx,
                            'position': left_wrist,
                            'bbox': {'x': x1, 'y': y1, 'width': x2-x1, 'height': y2-y1}
                        })
                    if right_wrist[0] > 0 and right_wrist[1] > 0:
                        hand_positions.append({
                            'person_id': idx,
                            'position': right_wrist,
                            'bbox': {'x': x1, 'y': y1, 'width': x2-x1, 'height': y2-y1}
                        })
                except (IndexError, TypeError):
                    continue
        
        # Check proximity between hands of different people
        for i, hand1 in enumerate(hand_positions):
            for hand2 in hand_positions[i+1:]:
                if hand1['person_id'] != hand2['person_id']:
                    dist = math.sqrt(
                        (hand1['position'][0] - hand2['position'][0])**2 +
                        (hand1['position'][1] - hand2['position'][1])**2
                    )
                    
                    if dist < self.hand_proximity_threshold:
                        detections.append({
                            'type': 'document',
                            'confidence': min(0.95, 0.5 + (1 - dist/self.hand_proximity_threshold) * 0.5),
                            'frame_number': frame_number,
                            'bbox': hand1['bbox'],
                            'details': f'Hand proximity: {dist:.0f}px between persons'
                        })
        
        return detections
    
    def _annotate_frame(self, frame, object_results, pose_results, detections):
        """Draw annotations on the frame."""
        # Draw pose skeletons
        for result in pose_results:
            annotated = result.plot(boxes=False)
            frame = cv2.addWeighted(frame, 0.5, annotated, 0.5, 0)
        
        # Draw detection boxes
        for det in detections:
            if 'bbox' not in det:
                continue
                
            bbox = det['bbox']
            color = self.colors.get(det['type'], self.colors['normal'])
            
            x1, y1 = int(bbox['x']), int(bbox['y'])
            x2, y2 = int(bbox['x'] + bbox['width']), int(bbox['y'] + bbox['height'])
            
            # Draw box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{det['type'].upper()}: {det['confidence']:.0%}"
            label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            
            # Background for label
            cv2.rectangle(frame, (x1, y1 - label_size[1] - 10), 
                         (x1 + label_size[0], y1), color, -1)
            cv2.putText(frame, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            # Draw alert icon
            cv2.circle(frame, (x2 - 15, y1 + 15), 10, color, -1)
            cv2.putText(frame, "!", (x2 - 19, y1 + 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        # Draw object detections (phones)
        for result in object_results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for box in boxes:
                cls = int(box.cls[0])
                if cls == self.PHONE_CLASS_ID:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    conf = float(box.conf[0])
                    
                    cv2.rectangle(frame, (x1, y1), (x2, y2), self.colors['phone'], 3)
                    label = f"PHONE: {conf:.0%}"
                    cv2.putText(frame, label, (x1, y1 - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.colors['phone'], 2)
        
        return frame
    
    def reset_tracking(self):
        """Reset position tracking data."""
        self.person_positions.clear()
        self.initial_positions.clear()


# Global detector instance
_detector = None

def get_detector():
    """Get or create the global detector instance."""
    global _detector
    if _detector is None:
        _detector = CheatingDetector()
    return _detector
