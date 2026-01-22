# Deployment Guide for Streamlit Community Cloud

## Prerequisites
- GitHub account
- Streamlit Community Cloud account
- Your code pushed to a GitHub repository

## Step 1: Create GitHub Repository

1. Go to https://github.com/new
2. Create a new repository (e.g., `teton-rewards-app`)
3. **DO NOT** initialize with README, .gitignore, or license (we already have these)

## Step 2: Push Your Code to GitHub

Open terminal/PowerShell in your project directory and run:

```bash
# Initialize git (if not already done)
git init

# Add all files
git add .

# Commit
git commit -m "Initial commit - Teton Rewards App"

# Add your GitHub repository as remote (replace YOUR_USERNAME and REPO_NAME)
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## Step 3: Deploy to Streamlit Cloud

1. Go to https://share.streamlit.io/
2. Click "New app"
3. Select your GitHub repository
4. Set:
   - **Branch**: `main` (or `master`)
   - **Main file path**: `app.py`
   - **App URL**: Choose a custom subdomain (e.g., `teton-rewards`)

## Step 4: Configure Secrets (IMPORTANT!)

1. In your Streamlit Cloud app dashboard, click "⚙️ Settings" → "Secrets"
2. Add the following secrets:

```toml
[TWILIO]
TWILIO_ACCOUNT_SID = "your_account_sid_here"
TWILIO_AUTH_TOKEN = "your_auth_token_here"
TWILIO_PHONE_NUMBER = "+12088213805"
```

**Note:** Replace the placeholder values with your actual Twilio credentials.

3. Click "Save"

## Step 5: Deploy

Click "Deploy" and wait for the app to build and deploy.

## Notes

- The database (`app.db`) will be created automatically on first run
- Uploads folder will be created automatically
- Your Twilio credentials are stored securely in Streamlit secrets (not in your code)

## Troubleshooting

- If deployment fails, check the logs in Streamlit Cloud dashboard
- Make sure all dependencies in `requirements.txt` are correct
- Verify secrets are set correctly in Streamlit Cloud settings
