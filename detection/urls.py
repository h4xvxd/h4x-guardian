from django.urls import path
from . import views

app_name = 'detection'

urlpatterns = [
    # Main pages
    path('', views.home, name='home'),
    path('upload/', views.upload_video, name='upload'),
    path('upload-image/', views.upload_image, name='upload_image'),
    path('live/', views.live_detection, name='live'),
    path('history/', views.detection_history, name='history'),
    
    # Video analysis
    path('analyze/<uuid:video_id>/', views.analyze_video, name='analyze'),
    path('video/<uuid:video_id>/', views.video_detail, name='video_detail'),
    path('delete/<uuid:video_id>/', views.delete_video, name='delete_video'),
    
    # Image analysis
    path('api/analyze-image/', views.analyze_image, name='analyze_image_api'),
    
    # Live detection API
    path('api/live/start/', views.start_live_session, name='start_live'),
    path('api/live/stop/', views.stop_live_session, name='stop_live'),
    path('api/live/frame/', views.process_live_frame, name='process_frame'),
    
    # Statistics API
    path('api/statistics/', views.get_statistics, name='statistics'),
    path('api/recent-detections/', views.get_recent_detections, name='recent_detections'),
]
