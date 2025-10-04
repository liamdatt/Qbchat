from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import json


class QuickBooksConnection(models.Model):
    """Model to store QuickBooks OAuth tokens and company information"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='qb_connection')
    
    # OAuth tokens
    access_token = models.TextField(help_text="QuickBooks access token")
    refresh_token = models.TextField(help_text="QuickBooks refresh token")
    token_expires_at = models.DateTimeField(help_text="When the access token expires")
    
    # Company information
    company_id = models.CharField(max_length=100, help_text="QuickBooks Company ID")
    company_name = models.CharField(max_length=200, blank=True, help_text="Company name from QuickBooks")
    
    # OAuth metadata
    scope = models.CharField(max_length=500, help_text="Granted OAuth scopes")
    state = models.CharField(max_length=100, blank=True, help_text="OAuth state parameter")
    
    # Timestamps
    connected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Connection status
    is_active = models.BooleanField(default=True, help_text="Whether the connection is active")
    
    class Meta:
        db_table = 'qb_connections'
        verbose_name = 'QuickBooks Connection'
        verbose_name_plural = 'QuickBooks Connections'
    
    def __str__(self):
        return f"{self.user.username} - {self.company_name or self.company_id}"
    
    @property
    def is_token_expired(self):
        """Check if the access token is expired"""
        return timezone.now() >= self.token_expires_at
    
    def update_tokens(self, access_token, refresh_token, expires_in):
        """Update the stored tokens"""
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.token_expires_at = timezone.now() + timezone.timedelta(seconds=expires_in)
        self.updated_at = timezone.now()
        self.save()


class QuickBooksAPILog(models.Model):
    """Log QuickBooks API calls for debugging and monitoring"""
    
    connection = models.ForeignKey(QuickBooksConnection, on_delete=models.CASCADE, related_name='api_logs')
    
    # Request details
    endpoint = models.CharField(max_length=200, help_text="API endpoint called")
    method = models.CharField(max_length=10, default='GET', help_text="HTTP method")
    request_data = models.TextField(blank=True, help_text="Request payload (if any)")
    
    # Response details
    status_code = models.IntegerField(help_text="HTTP response status code")
    response_data = models.TextField(blank=True, help_text="Response data")
    error_message = models.TextField(blank=True, help_text="Error message if request failed")
    
    # Timing
    created_at = models.DateTimeField(auto_now_add=True)
    response_time_ms = models.IntegerField(null=True, blank=True, help_text="Response time in milliseconds")
    
    class Meta:
        db_table = 'qb_api_logs'
        ordering = ['-created_at']
        verbose_name = 'QuickBooks API Log'
        verbose_name_plural = 'QuickBooks API Logs'
    
    def __str__(self):
        return f"{self.method} {self.endpoint} - {self.status_code}"