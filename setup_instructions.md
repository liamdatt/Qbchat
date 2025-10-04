# QuickBooks AI Chatbot Setup Instructions

## Overview
This Django application provides an AI-powered chatbot that integrates with QuickBooks Online using OAuth 2.0 authentication. Users can ask natural language questions about their QuickBooks data and get intelligent responses.

## Prerequisites
- Python 3.8+
- Django 4.2+
- QuickBooks Online account
- Intuit Developer account
- OpenAI API key (or other LLM provider)

## Setup Steps

### 1. Create QuickBooks App
1. Go to [Intuit Developer Portal](https://developer.intuit.com/)
2. Sign up/login and create a new app
3. Select "QuickBooks Online" as the platform
4. Note your **Client ID** and **Client Secret**
5. Configure Redirect URIs:
   - Development: `http://localhost:8000/oauth/callback/`
   - Production: `https://yourdomain.com/oauth/callback/`

### 2. Environment Configuration
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your credentials:
   ```env
   QB_CLIENT_ID=your_actual_client_id
   QB_CLIENT_SECRET=your_actual_client_secret
   QB_REDIRECT_URI=http://localhost:8000/oauth/callback/
   QB_SANDBOX_MODE=True
   OPENAI_API_KEY=your_openai_api_key
   ```

### 3. Install Dependencies
```bash
# Activate your virtual environment
source venv/Scripts/activate  # Windows
# source venv/bin/activate     # Linux/Mac

# Install packages
pip install -r requirements.txt
```

### 4. Database Setup
```bash
# Create and run migrations
python manage.py makemigrations qb_chatbot
python manage.py migrate

# Create a superuser
python manage.py createsuperuser
```

### 5. Run the Application
```bash
python manage.py runserver
```

Visit `http://localhost:8000` to see the application.

## OAuth 2.0 Flow Explanation

### How It Works:
1. **User clicks "Connect to QuickBooks"** → Redirects to Intuit's authorization server
2. **User authorizes your app** → Intuit redirects back with authorization code
3. **Your app exchanges code for tokens** → Gets access_token and refresh_token
4. **Store tokens securely** → Use access_token for API calls
5. **Refresh tokens automatically** → Access tokens expire in 60 minutes

### Key Components:

#### `QBOAuthClient` (`oauth_client.py`)
- Handles the complete OAuth flow
- Generates authorization URLs
- Exchanges codes for tokens
- Refreshes expired tokens
- Revokes tokens on disconnect

#### `QuickBooksConnection` Model
- Stores OAuth tokens and company information
- Tracks token expiration
- Manages connection status

#### OAuth Views
- `connect_quickbooks()`: Initiates OAuth flow
- `oauth_callback()`: Handles callback from QuickBooks
- `disconnect_quickbooks()`: Revokes tokens and disconnects

### Security Features:
- **State parameter validation**: Prevents CSRF attacks
- **Secure token storage**: Tokens stored in database
- **Automatic token refresh**: Handles expired tokens
- **Session management**: Validates user sessions

## API Client Usage

The `QuickBooksAPIClient` provides easy access to QB data:

```python
from qb_chatbot.models import QuickBooksConnection
from qb_chatbot.qb_client import QuickBooksAPIClient

# Get user's connection
connection = QuickBooksConnection.objects.get(user=user, is_active=True)

# Create API client
qb_client = QuickBooksAPIClient(connection)

# Get accounts
accounts = qb_client.get_accounts()

# Get recent transactions
transactions = qb_client.get_recent_transactions(limit=10)

# Search customers
customers = qb_client.get_customers(search_term="ABC Company")
```

## Next Steps

1. **Implement LangChain Agent**: Add the AI agent with QuickBooks tools
2. **Add Chat Interface**: Create the chat UI for user interactions
3. **Enhanced Error Handling**: Add comprehensive error handling
4. **Production Setup**: Configure for production deployment
5. **Testing**: Add unit and integration tests

## Troubleshooting

### Common Issues:

1. **OAuth Callback Errors**:
   - Verify redirect URI matches exactly in QB app settings
   - Check that QB_CLIENT_ID and QB_CLIENT_SECRET are correct

2. **Token Refresh Failures**:
   - Refresh tokens expire after 100 days of inactivity
   - Users need to reconnect if refresh token is invalid

3. **API Request Errors**:
   - Check that company_id is correct
   - Verify user has granted necessary permissions
   - Check API logs in Django admin

4. **Environment Issues**:
   - Ensure `.env` file is in project root
   - Verify all required environment variables are set

## API Endpoints Available

Once connected, you can access these QuickBooks entities:
- **Accounts**: Chart of accounts, balances
- **Customers**: Customer list and details
- **Vendors**: Vendor list and details
- **Items**: Products and services
- **Invoices**: Sales invoices
- **Bills**: Purchase bills
- **Payments**: Payment records
- **Transactions**: All transaction types

## Development Notes

- The app uses Django's built-in authentication
- OAuth tokens are automatically refreshed when needed
- All API calls are logged for debugging
- The system works with both sandbox and production QB environments
- Error handling includes graceful degradation and user-friendly messages

## Production Considerations

Before deploying to production:
1. Change `DEBUG = False` in settings
2. Set a strong `SECRET_KEY`
3. Configure proper `ALLOWED_HOSTS`
4. Use a production database (PostgreSQL recommended)
5. Set up proper logging
6. Configure HTTPS
7. Update redirect URIs in QuickBooks app settings
