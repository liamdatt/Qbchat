from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.urls import reverse
from django.conf import settings
import json
import logging
from urllib.parse import parse_qs, urlparse

from .models import QuickBooksConnection
from .oauth_client import QBOAuthClient
from .oauth_config import QBOAuthConfig
from .agent import QuickBooksAgent
from .qb_client import QuickBooksAPIClient

logger = logging.getLogger(__name__)


def home(request):
    """Home page with QuickBooks connection status"""
    context = {
        'is_connected': False,
        'company_name': None,
        'connection_date': None
    }
    
    if request.user.is_authenticated:
        try:
            connection = QuickBooksConnection.objects.get(user=request.user, is_active=True)
            context.update({
                'is_connected': True,
                'company_name': connection.company_name,
                'connection_date': connection.connected_at
            })
        except QuickBooksConnection.DoesNotExist:
            pass
    
    return render(request, 'qb_chatbot/home.html', context)


@login_required
def connect_quickbooks(request):
    """Initiate QuickBooks OAuth flow"""
    try:
        # Check if user already has an active connection
        existing_connection = QuickBooksConnection.objects.filter(
            user=request.user, 
            is_active=True
        ).first()
        
        if existing_connection:
            messages.info(request, 'You are already connected to QuickBooks.')
            return redirect('qb_chatbot:home')
        
        # Generate OAuth URL
        oauth_client = QBOAuthClient()
        auth_url, state = oauth_client.generate_authorization_url(request.user.id)
        
        # Store state in session for validation
        request.session['qb_oauth_state'] = state
        request.session['qb_oauth_user_id'] = request.user.id
        
        # Redirect to QuickBooks authorization
        return redirect(auth_url)
        
    except Exception as e:
        logger.error(f"Error initiating QuickBooks OAuth: {str(e)}")
        messages.error(request, 'Failed to connect to QuickBooks. Please try again.')
        return redirect('qb_chatbot:home')


def oauth_callback(request):
    """Handle OAuth callback from QuickBooks"""
    try:
        # Get parameters from callback
        code = request.GET.get('code')
        state = request.GET.get('state')
        company_id = request.GET.get('realmId')  # QuickBooks company ID
        error = request.GET.get('error')
        
        # Check for OAuth errors
        if error:
            error_description = request.GET.get('error_description', 'Unknown error')
            logger.error(f"OAuth error: {error} - {error_description}")
            messages.error(request, f'QuickBooks authorization failed: {error_description}')
            return redirect('qb_chatbot:home')
        
        # Validate required parameters
        if not all([code, state, company_id]):
            messages.error(request, 'Invalid callback from QuickBooks.')
            return redirect('qb_chatbot:home')
        
        # Validate state parameter
        stored_state = request.session.get('qb_oauth_state')
        stored_user_id = request.session.get('qb_oauth_user_id')
        
        if not stored_state or not stored_user_id:
            messages.error(request, 'OAuth session expired. Please try again.')
            return redirect('qb_chatbot:home')
        
        oauth_client = QBOAuthClient()
        if not oauth_client.validate_state(state, stored_state, stored_user_id):
            messages.error(request, 'Invalid OAuth state. Possible security issue.')
            return redirect('qb_chatbot:home')
        
        # Get the user (handle case where user might not be logged in during callback)
        if request.user.is_authenticated and request.user.id == stored_user_id:
            user = request.user
        else:
            try:
                user = User.objects.get(id=stored_user_id)
                # Log the user in if they're not already
                if not request.user.is_authenticated:
                    login(request, user)
            except User.DoesNotExist:
                messages.error(request, 'User session invalid.')
                return redirect('qb_chatbot:home')
        
        # Exchange code for tokens
        token_data = oauth_client.exchange_code_for_tokens(code, state)
        
        # Calculate token expiration
        from django.utils import timezone
        expires_at = timezone.now() + timezone.timedelta(seconds=token_data['expires_in'])
        
        # Store or update connection
        connection, created = QuickBooksConnection.objects.update_or_create(
            user=user,
            defaults={
                'access_token': token_data['access_token'],
                'refresh_token': token_data['refresh_token'],
                'token_expires_at': expires_at,
                'company_id': company_id,
                'scope': token_data.get('scope', QBOAuthConfig.DEFAULT_SCOPE),
                'is_active': True
            }
        )
        
        # Try to get company name from QuickBooks API
        try:
            qb_client = QuickBooksAPIClient(connection)
            company_info = qb_client.get_company_info()
            if company_info:
                connection.company_name = company_info.get('Name', '')
                connection.save()
        except Exception as e:
            logger.warning(f"Could not fetch company info: {str(e)}")
        
        # Clean up session
        request.session.pop('qb_oauth_state', None)
        request.session.pop('qb_oauth_user_id', None)
        
        action = "Connected" if created else "Reconnected"
        messages.success(request, f'{action} to QuickBooks successfully!')
        
        return redirect('qb_chatbot:success')
        
    except Exception as e:
        logger.error(f"OAuth callback error: {str(e)}")
        messages.error(request, 'Failed to complete QuickBooks connection.')
        return redirect('qb_chatbot:home')


@login_required
def disconnect_quickbooks(request):
    """Disconnect from QuickBooks"""
    try:
        connection = QuickBooksConnection.objects.get(user=request.user, is_active=True)
        
        # Try to revoke tokens with QuickBooks
        oauth_client = QBOAuthClient()
        revoke_success = oauth_client.revoke_tokens(connection.refresh_token)
        
        # Mark connection as inactive regardless of revoke result
        connection.is_active = False
        connection.save()
        
        if revoke_success:
            messages.success(request, 'Disconnected from QuickBooks successfully.')
        else:
            messages.warning(request, 'Disconnected locally. You may need to revoke access in your QuickBooks account.')
        
    except QuickBooksConnection.DoesNotExist:
        messages.info(request, 'No active QuickBooks connection found.')
    except Exception as e:
        logger.error(f"Error disconnecting from QuickBooks: {str(e)}")
        messages.error(request, 'Error disconnecting from QuickBooks.')
    
    return redirect('qb_chatbot:home')


def oauth_success(request):
    """Success page after OAuth connection"""
    return render(request, 'qb_chatbot/success.html')


@login_required
def chat_interface(request):
    """Chat interface (only available if connected to QuickBooks)"""
    try:
        connection = QuickBooksConnection.objects.get(user=request.user, is_active=True)
        context = {
            'company_name': connection.company_name or 'Your QuickBooks Company',
            'connected_date': connection.connected_at
        }
        return render(request, 'qb_chatbot/chat.html', context)
    except QuickBooksConnection.DoesNotExist:
        messages.error(request, 'Please connect to QuickBooks first.')
        return redirect('qb_chatbot:home')


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def chat_api(request):
    """API endpoint for chat messages"""
    try:
        # 1. Get the active QuickBooks connection for the logged-in user
        connection = QuickBooksConnection.objects.get(user=request.user, is_active=True)
        
        # 2. Decode the incoming message
        data = json.loads(request.body)
        message = data.get('message', '').strip()
        
        if not message:
            return JsonResponse({'error': 'No message provided'}, status=400)

        # 3. Initialize the API client and the LangChain agent
        qb_client = QuickBooksAPIClient(connection)
        
        # Use the Django session ID to maintain a separate memory for each user's conversation
        if request.session.session_key is None:
            request.session.save()
        session_id = request.session.session_key
        agent = QuickBooksAgent(qb_client, session_id)
        
        # 4. Get the response from the agent
        response = agent.ask(message)
        
        return JsonResponse({
            'response': response,
            'status': 'success'
        })
        
    except QuickBooksConnection.DoesNotExist:
        return JsonResponse({
            'error': 'Your QuickBooks account is not connected. Please connect it to start chatting.',
            'status': 'error'
        }, status=403)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON in request'}, status=400)
    except Exception as e:
        logger.error(f"Chat API error for user {request.user.username}: {str(e)}")
        return JsonResponse({
            'error': 'An internal server error occurred. Please try again later.',
            'status': 'error'
        }, status=500)


@login_required
def connection_status(request):
    """API endpoint to check QuickBooks connection status"""
    try:
        connection = QuickBooksConnection.objects.get(user=request.user, is_active=True)
        
        return JsonResponse({
            'connected': True,
            'company_name': connection.company_name,
            'company_id': connection.company_id,
            'connected_at': connection.connected_at.isoformat(),
            'token_expires_at': connection.token_expires_at.isoformat(),
            'is_token_expired': connection.is_token_expired
        })
        
    except QuickBooksConnection.DoesNotExist:
        return JsonResponse({
            'connected': False
        })