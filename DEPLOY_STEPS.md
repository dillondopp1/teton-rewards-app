# Quick Deployment Steps

## ✅ Already Done:
- ✅ Git repository initialized
- ✅ All files committed
- ✅ .gitignore created
- ✅ Code updated to use Streamlit secrets

## 📋 What You Need to Do:

### Step 1: Create GitHub Repository
1. Go to: https://github.com/new
2. Repository name: `teton-rewards-app` (or any name you prefer)
3. **IMPORTANT**: Leave it **empty** (don't check README, .gitignore, or license)
4. Click "Create repository"

### Step 2: Connect and Push to GitHub

After creating the repo, GitHub will show you commands. Use these (replace YOUR_USERNAME and REPO_NAME):

```powershell
cd "d:\Documents\Python APPS\Teton Running\Teton Rewards v3"
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
git branch -M main
git push -u origin main
```

**OR** if you prefer, I can create a batch file that does this - just tell me your GitHub username and repository name.

### Step 3: Deploy to Streamlit Cloud

1. Go to: https://share.streamlit.io/
2. Click "New app"
3. Connect your GitHub account (if not already)
4. Select your repository
5. Settings:
   - **Branch**: `main`
   - **Main file path**: `app.py`
   - **App URL**: Choose a name (e.g., `teton-rewards`)
6. Click "Deploy"

### Step 4: Add Twilio Secrets (CRITICAL!)

1. In Streamlit Cloud dashboard, click **⚙️ Settings** → **Secrets**
2. Paste this exactly:

```toml
[TWILIO]
TWILIO_ACCOUNT_SID = "your_account_sid_here"
TWILIO_AUTH_TOKEN = "your_auth_token_here"
TWILIO_PHONE_NUMBER = "+12088213805"
```

**Note:** Replace the placeholder values with your actual Twilio credentials.

3. Click **Save**

### Step 5: Wait for Deployment

The app will automatically redeploy. Check the logs if there are any errors.

---

## 🚀 Quick Command Reference

If you want me to create the push commands for you, just provide:
- Your GitHub username
- Your repository name

And I'll generate the exact commands!
