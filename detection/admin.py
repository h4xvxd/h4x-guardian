from django.contrib import admin
from .models import VideoUpload, DetectionResult, LiveSession


@admin.register(VideoUpload)
class VideoUploadAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'total_detections', 'uploaded_at']
    list_filter = ['status', 'uploaded_at']
    search_fields = ['title']
    readonly_fields = ['id', 'uploaded_at', 'total_detections', 'phone_detections', 
                       'posture_detections', 'position_detections', 'document_detections']


@admin.register(DetectionResult)
class DetectionResultAdmin(admin.ModelAdmin):
    list_display = ['detection_type', 'confidence', 'timestamp', 'created_at']
    list_filter = ['detection_type', 'created_at']
    search_fields = ['video__title', 'session__name']


@admin.register(LiveSession)
class LiveSessionAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'total_detections', 'started_at']
    list_filter = ['is_active', 'started_at']
    search_fields = ['name']
