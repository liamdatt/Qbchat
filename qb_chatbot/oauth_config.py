"""
QuickBooks OAuth 2.0 Configuration
"""
import os
from django.conf import settings
from decouple import config

# QuickBooks OAuth Configuration
class QBOAuthConfig:
    # OAuth endpoints
    AUTHORIZATION_URL = "https://appcenter.intuit.com/connect/oauth2"
    TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
    REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"
    
    # API endpoints
    SANDBOX_BASE_URL = "https://sandbox-quickbooks.api.intuit.com"
    PRODUCTION_BASE_URL = "https://quickbooks.api.intuit.com"
    
    # OAuth scopes
    DEFAULT_SCOPE = "com.intuit.quickbooks.accounting"
    
    # Client credentials (should be set via environment variables)
    CLIENT_ID = config('QB_CLIENT_ID', default='')
    CLIENT_SECRET = config('QB_CLIENT_SECRET', default='')
    
    # Environment settings
    SANDBOX_MODE = config('QB_SANDBOX_MODE', default=True, cast=bool)
    
    # Redirect URI (should match what's configured in your QB app)
    REDIRECT_URI = config('QB_REDIRECT_URI', default='http://localhost:8000/oauth/callback/')
    
    @classmethod
    def get_base_url(cls):
        """Get the appropriate base URL based on environment"""
        return cls.SANDBOX_BASE_URL if cls.SANDBOX_MODE else cls.PRODUCTION_BASE_URL
    
    @classmethod
    def validate_config(cls):
        """Validate that all required configuration is present"""
        missing = []
        
        if not cls.CLIENT_ID:
            missing.append('QB_CLIENT_ID')
        if not cls.CLIENT_SECRET:
            missing.append('QB_CLIENT_SECRET')
        if not cls.REDIRECT_URI:
            missing.append('QB_REDIRECT_URI')
            
        if missing:
            raise ValueError(f"Missing QuickBooks OAuth configuration: {', '.join(missing)}")
        
        return True
