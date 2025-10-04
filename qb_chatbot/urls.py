from django.urls import path
from . import views

app_name = 'qb_chatbot'

urlpatterns = [
    # Main pages
    path('', views.home, name='home'),
    path('chat/', views.chat_interface, name='chat'),
    
    # OAuth flow
    path('connect/', views.connect_quickbooks, name='connect'),
    path('disconnect/', views.disconnect_quickbooks, name='disconnect'),
    path('success/', views.oauth_success, name='success'),
    
    # API endpoints
    path('api/chat/', views.chat_api, name='chat_api'),
    path('api/status/', views.connection_status, name='connection_status'),
]
