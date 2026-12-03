"""
Views for the Classroom Cheating Detection application.
"""

import os
import json
import base64
import cv2
import numpy as np
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone
from django.conf import settings
from django.db.models import Sum, Count
from django.db.models.functions import TruncDate

from .models import VideoUpload, DetectionResult, LiveSession
from .detector import get_detector
from .video_processor import VideoProcessor, WebcamProcessor, ensure_media_dirs

import threading

# Global webcam processor for live detection
_webcam_processor = None
_current_session = None


def home(request):
    """Dashboard home page with statistics."""
    # Get recent videos
    recent_videos = VideoUpload.objects.filter(status='completed')[:5]
    
    # Get statistics
    total_videos = VideoUpload.objects.filter(status='completed').count()
    
    # Detection statistics
    total_detections = DetectionResult.objects.count()
    detection_stats = DetectionResult.objects.values('detection_type').annotate(
        count=Count('id')
    )
    
    stats_dict = {s['detection_type']: s['count'] for s in detection_stats}
    
    # Active session
    active_session = LiveSession.objects.filter(is_active=True).first()
    
    context = {
        'recent_videos': recent_videos,
        'total_videos': total_videos,
        'total_detections': total_detections,
        'phone_detections': stats_dict.get('phone', 0),
        'posture_detections': stats_dict.get('posture', 0),
        'position_detections': stats_dict.get('position', 0),
        'document_detections': stats_dict.get('document', 0),
        'active_session': active_session,
    }
    
    return render(request, 'detection/home.html', context)


def upload_video(request):
    """Handle video upload page and form submission."""
    if request.method == 'POST':
        ensure_media_dirs()
        
        video_file = request.FILES.get('video')
        title = request.POST.get('title', 'Untitled Video')
        
        if not video_file:
            return JsonResponse({'error': 'No video file provided'}, status=400)
        
        # Create video upload record
        video = VideoUpload.objects.create(
            title=title,
            video_file=video_file,
            status='pending'
        )
        
        # Generate thumbnail
        video_path = video.video_file.path
        thumb_filename = f"{video.id}_thumb.jpg"
        thumb_path = os.path.join(settings.MEDIA_ROOT, 'thumbnails', thumb_filename)
        
        processor = VideoProcessor(video_path)
        if processor.generate_thumbnail(thumb_path):
            video.thumbnail = f'thumbnails/{thumb_filename}'
            video.duration = processor.duration
            video.save()
        
        return JsonResponse({
            'success': True,
            'video_id': str(video.id),
            'redirect_url': f'/analyze/{video.id}/'
        })
    
    return render(request, 'detection/upload.html')


def analyze_video(request, video_id):
    """Analyze an uploaded video for cheating behaviors."""
    video = get_object_or_404(VideoUpload, id=video_id)
    
    if request.method == 'POST' or video.status == 'pending':
        # Start analysis in background
        thread = threading.Thread(target=_process_video, args=(video,))
        thread.start()
        
        video.status = 'processing'
        video.save()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'processing', 'video_id': str(video.id)})
    
    # Get analysis results
    detections = video.detections.all()
    
    context = {
        'video': video,
        'detections': detections,
    }
    
    return render(request, 'detection/analyze.html', context)


def _process_video(video):
    """Background task to process video."""
    try:
        video.status = 'processing'
        video.save()
        
        detector = get_detector()
        detector.reset_tracking()
        
        video_path = video.video_file.path
        processor = VideoProcessor(video_path)
        
        all_detections = []
        processed_frames = []
        frame_skip = max(1, int(processor.fps / 5))  # Process ~5 frames per second
        
        detection_counts = {'phone': 0, 'posture': 0, 'position': 0, 'document': 0}
        
        for frame, frame_number in processor.get_frames(skip_frames=frame_skip):
            result = detector.detect_frame(frame, frame_number)
            processed_frames.append(result['annotated_frame'])
            
            for det in result['detections']:
                timestamp = frame_number / processor.fps
                
                # Create detection record
                DetectionResult.objects.create(
                    video=video,
                    detection_type=det['type'],
                    confidence=det['confidence'],
                    timestamp=timestamp,
                    frame_number=frame_number,
                    bbox_x=det.get('bbox', {}).get('x'),
                    bbox_y=det.get('bbox', {}).get('y'),
                    bbox_width=det.get('bbox', {}).get('width'),
                    bbox_height=det.get('bbox', {}).get('height'),
                )
                
                detection_counts[det['type']] += 1
        
        # Save processed video
        if processed_frames:
            output_filename = f"{video.id}_processed.mp4"
            output_path = os.path.join(settings.MEDIA_ROOT, 'processed', output_filename)
            result = processor.save_processed_video(processed_frames, output_path)
            # Handle both old (bool) and new (tuple) return format
            if isinstance(result, tuple):
                success, actual_path = result
                # Get relative path from media root
                rel_path = os.path.relpath(actual_path, settings.MEDIA_ROOT)
                video.processed_video = rel_path.replace('\\', '/')
            else:
                video.processed_video = f'processed/{output_filename}'
        
        # Update video statistics
        video.phone_detections = detection_counts['phone']
        video.posture_detections = detection_counts['posture']
        video.position_detections = detection_counts['position']
        video.document_detections = detection_counts['document']
        video.total_detections = sum(detection_counts.values())
        video.status = 'completed'
        video.save()
        
    except Exception as e:
        video.status = 'failed'
        video.save()
        print(f"Error processing video: {e}")


def video_detail(request, video_id):
    """View details of an analyzed video."""
    video = get_object_or_404(VideoUpload, id=video_id)
    detections = video.detections.all()
    
    context = {
        'video': video,
        'detections': detections,
    }
    
    return render(request, 'detection/video_detail.html', context)


def delete_video(request, video_id):
    """Delete a video and its detections."""
    video = get_object_or_404(VideoUpload, id=video_id)
    video.delete()
    return redirect('detection:history')


def live_detection(request):
    """Live detection page with webcam feed."""
    active_session = LiveSession.objects.filter(is_active=True).first()
    
    context = {
        'active_session': active_session,
    }
    
    return render(request, 'detection/live.html', context)


@csrf_exempt
@require_POST
def start_live_session(request):
    """Start a new live detection session."""
    global _webcam_processor, _current_session
    
    # End any existing session
    LiveSession.objects.filter(is_active=True).update(is_active=False, ended_at=timezone.now())
    
    # Create new session
    session = LiveSession.objects.create(
        name=f"Live Session {timezone.now().strftime('%Y-%m-%d %H:%M')}",
        is_active=True
    )
    _current_session = session
    
    # Reset detector tracking
    detector = get_detector()
    detector.reset_tracking()
    
    return JsonResponse({
        'success': True,
        'session_id': str(session.id),
        'message': 'Live session started'
    })


@csrf_exempt
@require_POST
def stop_live_session(request):
    """Stop the current live detection session."""
    global _webcam_processor, _current_session
    
    session = LiveSession.objects.filter(is_active=True).first()
    if session:
        session.end_session()
    
    _current_session = None
    
    return JsonResponse({
        'success': True,
        'message': 'Live session stopped'
    })


@csrf_exempt
@require_POST
def process_live_frame(request):
    """Process a frame from the webcam."""
    global _current_session
    
    try:
        data = json.loads(request.body)
        frame_data = data.get('frame', '')
        
        # Decode base64 image
        if ',' in frame_data:
            frame_data = frame_data.split(',')[1]
        
        frame_bytes = base64.b64decode(frame_data)
        frame_array = np.frombuffer(frame_bytes, dtype=np.uint8)
        frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)
        
        if frame is None:
            return JsonResponse({'error': 'Invalid frame data'}, status=400)
        
        # Process frame
        detector = get_detector()
        result = detector.detect_frame(frame)
        
        detections = result['detections']
        
        # Save detections to database if session is active
        session = LiveSession.objects.filter(is_active=True).first()
        if session and detections:
            for det in detections:
                DetectionResult.objects.create(
                    session=session,
                    detection_type=det['type'],
                    confidence=det['confidence'],
                    timestamp=timezone.now().timestamp(),
                    bbox_x=det.get('bbox', {}).get('x'),
                    bbox_y=det.get('bbox', {}).get('y'),
                    bbox_width=det.get('bbox', {}).get('width'),
                    bbox_height=det.get('bbox', {}).get('height'),
                )
            
            # Update session counts
            session.total_detections += len(detections)
            for det in detections:
                if det['type'] == 'phone':
                    session.phone_detections += 1
                elif det['type'] == 'posture':
                    session.posture_detections += 1
                elif det['type'] == 'position':
                    session.position_detections += 1
                elif det['type'] == 'document':
                    session.document_detections += 1
            session.save()
        
        # Encode annotated frame back to base64
        _, buffer = cv2.imencode('.jpg', result['annotated_frame'], [cv2.IMWRITE_JPEG_QUALITY, 80])
        annotated_base64 = base64.b64encode(buffer).decode('utf-8')
        
        return JsonResponse({
            'success': True,
            'annotated_frame': f'data:image/jpeg;base64,{annotated_base64}',
            'detections': [
                {
                    'type': d['type'],
                    'confidence': d['confidence'],
                    'details': d.get('details', '')
                } for d in detections
            ]
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def detection_history(request):
    """View detection history."""
    videos = VideoUpload.objects.all()
    sessions = LiveSession.objects.all()[:10]
    
    # Filter by type if specified
    detection_type = request.GET.get('type')
    if detection_type:
        detections = DetectionResult.objects.filter(detection_type=detection_type)
    else:
        detections = DetectionResult.objects.all()[:100]
    
    context = {
        'videos': videos,
        'sessions': sessions,
        'detections': detections,
        'detection_type': detection_type,
    }
    
    return render(request, 'detection/history.html', context)


@require_GET
def get_statistics(request):
    """API endpoint for Chart.js statistics."""
    # Detection type distribution
    type_stats = DetectionResult.objects.values('detection_type').annotate(
        count=Count('id')
    )
    
    # Daily detections (last 7 days)
    from datetime import timedelta
    end_date = timezone.now()
    start_date = end_date - timedelta(days=7)
    
    daily_stats = DetectionResult.objects.filter(
        created_at__gte=start_date
    ).annotate(
        date=TruncDate('created_at')
    ).values('date').annotate(
        count=Count('id')
    ).order_by('date')
    
    # Format for Chart.js
    type_data = {
        'labels': ['Phone', 'Posture', 'Position', 'Document'],
        'data': [0, 0, 0, 0]
    }
    
    type_map = {'phone': 0, 'posture': 1, 'position': 2, 'document': 3}
    for stat in type_stats:
        idx = type_map.get(stat['detection_type'])
        if idx is not None:
            type_data['data'][idx] = stat['count']
    
    daily_data = {
        'labels': [],
        'data': []
    }
    
    for stat in daily_stats:
        daily_data['labels'].append(stat['date'].strftime('%b %d'))
        daily_data['data'].append(stat['count'])
    
    return JsonResponse({
        'type_distribution': type_data,
        'daily_detections': daily_data
    })


@require_GET
def get_recent_detections(request):
    """API endpoint for recent detections."""
    detections = DetectionResult.objects.select_related('video', 'session')[:20]
    
    data = []
    for det in detections:
        source = det.video.title if det.video else (det.session.name if det.session else 'Unknown')
        data.append({
            'type': det.detection_type,
            'type_display': det.get_detection_type_display(),
            'confidence': det.confidence,
            'timestamp': det.timestamp,
            'source': source,
            'created_at': det.created_at.isoformat()
        })
    
    return JsonResponse({'detections': data})


def upload_image(request):
    """Handle image upload page for single image analysis."""
    return render(request, 'detection/upload_image.html')


@csrf_exempt
@require_POST
def analyze_image(request):
    """API endpoint to analyze an uploaded image for cheating behaviors."""
    try:
        ensure_media_dirs()
        
        # Handle both file upload and base64 data
        if 'image' in request.FILES:
            image_file = request.FILES['image']
            # Read file and convert to numpy array
            file_bytes = np.frombuffer(image_file.read(), np.uint8)
            frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        elif request.content_type == 'application/json':
            data = json.loads(request.body)
            frame_data = data.get('image', '')
            
            # Decode base64 image
            if ',' in frame_data:
                frame_data = frame_data.split(',')[1]
            
            frame_bytes = base64.b64decode(frame_data)
            frame_array = np.frombuffer(frame_bytes, dtype=np.uint8)
            frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)
        else:
            return JsonResponse({'error': 'No image provided'}, status=400)
        
        if frame is None:
            return JsonResponse({'error': 'Invalid image data'}, status=400)
        
        # Get frame dimensions
        height, width = frame.shape[:2]
        
        # Process the image
        detector = get_detector()
        detector.reset_tracking()  # Reset for fresh image analysis
        result = detector.detect_frame(frame, 0)
        
        detections = result['detections']
        
        # Count detections by type
        detection_counts = {'phone': 0, 'posture': 0, 'position': 0, 'document': 0}
        detection_details = []
        
        for det in detections:
            det_type = det['type']
            if det_type in detection_counts:
                detection_counts[det_type] += 1
            
            detection_details.append({
                'type': det_type,
                'type_display': {
                    'phone': 'Phone Usage',
                    'posture': 'Wrong Posture',
                    'position': 'Left Position',
                    'document': 'Document Passing'
                }.get(det_type, det_type),
                'confidence': round(det['confidence'] * 100, 1),
                'details': det.get('details', ''),
                'bbox': det.get('bbox', {})
            })
        
        # Encode annotated frame to base64
        _, buffer = cv2.imencode('.jpg', result['annotated_frame'], [cv2.IMWRITE_JPEG_QUALITY, 90])
        annotated_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # Save the annotated image
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f"analyzed_{timestamp}.jpg"
        output_path = os.path.join(settings.MEDIA_ROOT, 'screenshots', output_filename)
        cv2.imwrite(output_path, result['annotated_frame'])
        
        return JsonResponse({
            'success': True,
            'annotated_image': f'data:image/jpeg;base64,{annotated_base64}',
            'download_url': f'/media/screenshots/{output_filename}',
            'image_dimensions': {'width': width, 'height': height},
            'total_detections': len(detections),
            'detection_counts': detection_counts,
            'detections': detection_details,
            'summary': {
                'has_phone': detection_counts['phone'] > 0,
                'has_posture_issue': detection_counts['posture'] > 0,
                'has_position_issue': detection_counts['position'] > 0,
                'has_document_passing': detection_counts['document'] > 0,
                'is_cheating_detected': len(detections) > 0
            }
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

