"""
QuickBooks OAuth 2.0 Client
Handles the complete OAuth flow including token management and refresh
"""
import requests
import secrets
import urllib.parse
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from django.utils import timezone
from .oauth_config import QBOAuthConfig
from .models import QuickBooksConnection


class QBOAuthClient:
    """QuickBooks OAuth 2.0 client"""
    
    def __init__(self):
        # Validate configuration on initialization
        QBOAuthConfig.validate_config()
        self.config = QBOAuthConfig
    
    def generate_authorization_url(self, user_id: int) -> Tuple[str, str]:
        """
        Generate the authorization URL to redirect users to QuickBooks
        
        Returns:
            Tuple of (authorization_url, state) where state should be stored for validation
        """
        # Generate a secure random state parameter
        state = secrets.token_urlsafe(32)
        
        # Build authorization parameters
        params = {
            'client_id': self.config.CLIENT_ID,
            'scope': self.config.DEFAULT_SCOPE,
            'redirect_uri': self.config.REDIRECT_URI,
            'response_type': 'code',
            'access_type': 'offline',
            'state': f"{user_id}:{state}"  # Include user_id in state for validation
        }
        
        # Build the full authorization URL
        auth_url = f"{self.config.AUTHORIZATION_URL}?{urllib.parse.urlencode(params)}"
        
        return auth_url, state
    
    def exchange_code_for_tokens(self, authorization_code: str, state: str) -> Dict:
        """
        Exchange authorization code for access and refresh tokens
        
        Args:
            authorization_code: The code received from the callback
            state: The state parameter to validate
            
        Returns:
            Dictionary containing token information
        """
        # Prepare token exchange request
        data = {
            'grant_type': 'authorization_code',
            'code': authorization_code,
            'redirect_uri': self.config.REDIRECT_URI,
            'client_id': self.config.CLIENT_ID,
            'client_secret': self.config.CLIENT_SECRET
        }
        
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        try:
            response = requests.post(
                self.config.TOKEN_URL,
                data=data,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            
            token_data = response.json()
            
            # Validate required fields are present
            required_fields = ['access_token', 'refresh_token', 'expires_in']
            for field in required_fields:
                if field not in token_data:
                    raise ValueError(f"Missing required field in token response: {field}")
            
            return token_data
            
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to exchange authorization code for tokens: {str(e)}")
        except ValueError as e:
            raise Exception(f"Invalid token response: {str(e)}")
    
    def refresh_access_token(self, refresh_token: str) -> Dict:
        """
        Refresh an expired access token using the refresh token
        
        Args:
            refresh_token: The refresh token
            
        Returns:
            Dictionary containing new token information
        """
        data = {
            'grant_type': 'refresh_token',
            'refresh_token': refresh_token,
            'client_id': self.config.CLIENT_ID,
            'client_secret': self.config.CLIENT_SECRET
        }
        
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        try:
            response = requests.post(
                self.config.TOKEN_URL,
                data=data,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            
            token_data = response.json()
            
            # Validate required fields
            required_fields = ['access_token', 'expires_in']
            for field in required_fields:
                if field not in token_data:
                    raise ValueError(f"Missing required field in refresh response: {field}")
            
            # If no new refresh token is provided, keep the old one
            if 'refresh_token' not in token_data:
                token_data['refresh_token'] = refresh_token
            
            return token_data
            
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to refresh access token: {str(e)}")
        except ValueError as e:
            raise Exception(f"Invalid refresh token response: {str(e)}")
    
    def revoke_tokens(self, refresh_token: str) -> bool:
        """
        Revoke the user's tokens (disconnect the app)
        
        Args:
            refresh_token: The refresh token to revoke
            
        Returns:
            True if successful, False otherwise
        """
        data = {
            'token': refresh_token,
            'client_id': self.config.CLIENT_ID,
            'client_secret': self.config.CLIENT_SECRET
        }
        
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        try:
            response = requests.post(
                self.config.REVOKE_URL,
                data=data,
                headers=headers,
                timeout=30
            )
            # QuickBooks returns 200 even for invalid tokens
            return response.status_code == 200
            
        except requests.exceptions.RequestException:
            return False
    
    def get_valid_access_token(self, connection: QuickBooksConnection) -> str:
        """
        Get a valid access token, refreshing if necessary
        
        Args:
            connection: QuickBooksConnection instance
            
        Returns:
            Valid access token
            
        Raises:
            Exception if unable to get valid token
        """
        # Check if current token is still valid
        if not connection.is_token_expired:
            return connection.access_token
        
        # Token is expired, try to refresh
        try:
            token_data = self.refresh_access_token(connection.refresh_token)
            
            # Update the connection with new tokens
            connection.update_tokens(
                access_token=token_data['access_token'],
                refresh_token=token_data['refresh_token'],
                expires_in=token_data['expires_in']
            )
            
            return connection.access_token
            
        except Exception as e:
            # Mark connection as inactive if we can't refresh
            connection.is_active = False
            connection.save()
            raise Exception(f"Unable to refresh access token: {str(e)}")
    
    def validate_state(self, received_state: str, expected_state: str, user_id: int) -> bool:
        """
        Validate the OAuth state parameter
        
        Args:
            received_state: State received from callback
            expected_state: State we generated
            user_id: Expected user ID
            
        Returns:
            True if state is valid
        """
        try:
            # Parse the received state
            if ':' not in received_state:
                return False
            
            received_user_id, received_token = received_state.split(':', 1)
            
            # Validate user ID matches
            if int(received_user_id) != user_id:
                return False
            
            # Validate token matches
            return received_token == expected_state
            
        except (ValueError, TypeError):
            return False
