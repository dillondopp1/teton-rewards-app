# PowerShell script to push to GitHub
# Replace YOUR_USERNAME and REPO_NAME with your actual values

param(
    [Parameter(Mandatory=$true)]
    [string]$GitHubUsername,
    
    [Parameter(Mandatory=$true)]
    [string]$RepoName
)

Write-Host "🚀 Pushing to GitHub..." -ForegroundColor Green

# Add remote (remove if exists first)
git remote remove origin 2>$null
git remote add origin "https://github.com/$GitHubUsername/$RepoName.git"

# Rename branch to main if needed
git branch -M main

# Push to GitHub
Write-Host "📤 Pushing code to GitHub..." -ForegroundColor Yellow
git push -u origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Successfully pushed to GitHub!" -ForegroundColor Green
    Write-Host "🔗 Repository URL: https://github.com/$GitHubUsername/$RepoName" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Yellow
    Write-Host "1. Go to https://share.streamlit.io/" -ForegroundColor White
    Write-Host "2. Click 'New app' and select your repository" -ForegroundColor White
    Write-Host "3. Set main file to: app.py" -ForegroundColor White
    Write-Host "4. Add Twilio secrets in Settings → Secrets" -ForegroundColor White
} else {
    Write-Host "❌ Error pushing to GitHub. Make sure:" -ForegroundColor Red
    Write-Host "   - The repository exists on GitHub" -ForegroundColor Red
    Write-Host "   - You have push access" -ForegroundColor Red
    Write-Host "   - You're authenticated (use GitHub Desktop or git credential manager)" -ForegroundColor Red
}
