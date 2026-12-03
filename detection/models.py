from django.db import models
from django.utils import timezone
import uuid


class VideoUpload(models.Model):
    """Model to store uploaded videos and their analysis status."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200, default="Untitled Video")
    video_file = models.FileField(upload_to='videos/')
    thumbnail = models.ImageField(upload_to='thumbnails/', null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    duration = models.FloatField(null=True, blank=True)  # Duration in seconds
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Analysis results summary
    total_detections = models.IntegerField(default=0)
    phone_detections = models.IntegerField(default=0)
    posture_detections = models.IntegerField(default=0)
    position_detections = models.IntegerField(default=0)
    document_detections = models.IntegerField(default=0)
    
    processed_video = models.FileField(upload_to='processed/', null=True, blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.title} - {self.uploaded_at.strftime('%Y-%m-%d %H:%M')}"


class DetectionResult(models.Model):
    """Individual detection events with timestamps and details."""
    
    DETECTION_TYPES = [
        ('phone', 'Phone Usage'),
        ('posture', 'Wrong Posture'),
        ('position', 'Left Position'),
        ('document', 'Document Passing'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    video = models.ForeignKey(VideoUpload, on_delete=models.CASCADE, related_name='detections', null=True, blank=True)
    session = models.ForeignKey('LiveSession', on_delete=models.CASCADE, related_name='detections', null=True, blank=True)
    
    detection_type = models.CharField(max_length=20, choices=DETECTION_TYPES)
    confidence = models.FloatField()
    timestamp = models.FloatField(help_text="Timestamp in seconds from video start")
    frame_number = models.IntegerField(null=True, blank=True)
    
    # Bounding box coordinates (normalized 0-1)
    bbox_x = models.FloatField(null=True, blank=True)
    bbox_y = models.FloatField(null=True, blank=True)
    bbox_width = models.FloatField(null=True, blank=True)
    bbox_height = models.FloatField(null=True, blank=True)
    
    # Screenshot of the detection moment
    screenshot = models.ImageField(upload_to='screenshots/', null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.get_detection_type_display()} at {self.timestamp:.2f}s ({self.confidence:.0%})"


class LiveSession(models.Model):
    """Track live detection sessions."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200, default="Live Session")
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    # Session statistics
    total_detections = models.IntegerField(default=0)
    phone_detections = models.IntegerField(default=0)
    posture_detections = models.IntegerField(default=0)
    position_detections = models.IntegerField(default=0)
    document_detections = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['-started_at']
    
    def __str__(self):
        return f"{self.name} - {self.started_at.strftime('%Y-%m-%d %H:%M')}"
    
    def end_session(self):
        self.is_active = False
        self.ended_at = timezone.now()
        self.save()
