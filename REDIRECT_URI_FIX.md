# 🔧 QuickBooks OAuth Redirect URI Fix

## ❌ The Problem
You're getting this error:
> "The redirect_uri query parameter value is invalid. Make sure it is listed in the Redirect URIs section on your app's keys tab and matches it exactly."

This happens because the redirect URI in your QuickBooks app doesn't match exactly what your code is sending.

## ✅ The Solution

### Step 1: Check Your Current URL Structure
Your Django app URLs are set up as:
- **Home**: `http://localhost:8000/`
- **Connect**: `http://localhost:8000/connect/`
- **OAuth Callback**: `http://localhost:8000/oauth/callback/`
- **Chat**: `http://localhost:8000/chat/`

### Step 2: Configure QuickBooks App Redirect URI

1. **Go to your QuickBooks Developer Console**:
   - Visit: https://developer.intuit.com/
   - Login and go to "My Apps"
   - Select your app

2. **Go to the "Keys & OAuth" tab**

3. **In the "Redirect URIs" section, add EXACTLY**:
   ```
   http://localhost:8000/oauth/callback/
   ```

4. **Important**: Make sure it matches EXACTLY including:
   - ✅ `http://` (not `https://` for localhost)
   - ✅ `localhost:8000` (correct port)
   - ✅ `/oauth/callback/` (exact path)
   - ✅ Trailing slash `/` at the end

### Step 3: Create Your .env File

Create a `.env` file in your project root with:
```env
# QuickBooks OAuth Configuration
QB_CLIENT_ID=your_actual_client_id_from_qb_developer_console
QB_CLIENT_SECRET=your_actual_client_secret_from_qb_developer_console
QB_REDIRECT_URI=http://localhost:8000/oauth/callback/
QB_SANDBOX_MODE=True

# OpenAI API Key (for the AI chatbot)
OPENAI_API_KEY=your_openai_api_key_here
```

### Step 4: Test the Flow

1. **Start your server** (make sure virtual environment is activated):
   ```bash
   # Activate venv first
   .\venv\Scripts\Activate.ps1
   
   # Then start server
   python manage.py runserver
   ```

2. **Visit**: http://localhost:8000

3. **Create a user account**:
   - Go to: http://localhost:8000/admin/
   - Create a superuser if you haven't: `python manage.py createsuperuser`
   - Login and create a user account

4. **Test OAuth flow**:
   - Go back to: http://localhost:8000
   - Login with your user account
   - Click "Connect to QuickBooks"
   - You should be redirected to QuickBooks authorization page
   - After authorizing, you should be redirected back successfully

## 🔍 Common Issues & Solutions

### Issue 1: "Module not found" errors
**Solution**: Make sure virtual environment is activated:
```bash
.\venv\Scripts\Activate.ps1
```

### Issue 2: Still getting redirect_uri error
**Solution**: Double-check that the redirect URI in your QB app settings matches EXACTLY:
- QuickBooks App Setting: `http://localhost:8000/oauth/callback/`
- Your .env file: `QB_REDIRECT_URI=http://localhost:8000/oauth/callback/`

### Issue 3: Different port number
If you're running on a different port (like 8080), update BOTH:
- QuickBooks app redirect URI: `http://localhost:8080/oauth/callback/`
- Your .env file: `QB_REDIRECT_URI=http://localhost:8080/oauth/callback/`

### Issue 4: HTTPS vs HTTP
- **Development (localhost)**: Use `http://`
- **Production**: Use `https://yourdomain.com/oauth/callback/`

## 📋 Checklist

- [ ] QuickBooks app redirect URI set to: `http://localhost:8000/oauth/callback/`
- [ ] .env file created with correct QB_CLIENT_ID and QB_CLIENT_SECRET
- [ ] .env file has QB_REDIRECT_URI=http://localhost:8000/oauth/callback/
- [ ] Virtual environment activated
- [ ] Django server running on port 8000
- [ ] User account created in Django admin
- [ ] Tested the OAuth flow

## 🎯 Next Steps After OAuth Works

Once OAuth is working, we'll build:
1. **LangChain AI Agent** with QuickBooks tools
2. **Chat Interface** for natural language queries
3. **QuickBooks Data Integration** for real-time responses

The OAuth foundation is solid - we just need the redirect URI to match exactly!
