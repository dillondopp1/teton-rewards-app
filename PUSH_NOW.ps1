# Quick push script - Replace YOUR_USERNAME with your GitHub username

$GitHubUsername = Read-Host "Enter your GitHub username"
$RepoName = "teton-rewards-app"

Write-Host ""
Write-Host "🚀 Setting up remote and pushing to GitHub..." -ForegroundColor Green
Write-Host "Repository: https://github.com/$GitHubUsername/$RepoName" -ForegroundColor Cyan
Write-Host ""

# Remove existing remote if any
git remote remove origin 2>$null

# Add remote
git remote add origin "https://github.com/$GitHubUsername/$RepoName.git"

# Rename branch to main
git branch -M main

# Push
Write-Host "📤 Pushing code..." -ForegroundColor Yellow
git push -u origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "✅ SUCCESS! Code pushed to GitHub!" -ForegroundColor Green
    Write-Host ""
    Write-Host "🔗 Repository: https://github.com/$GitHubUsername/$RepoName" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Next: Deploy to Streamlit Cloud at https://share.streamlit.io/" -ForegroundColor Yellow
} else {
    Write-Host ""
    Write-Host "❌ Error! Make sure:" -ForegroundColor Red
    Write-Host "   - Repository exists: https://github.com/$GitHubUsername/$RepoName" -ForegroundColor Red
    Write-Host "   - You're logged into GitHub (use GitHub Desktop or git credential manager)" -ForegroundColor Red
    Write-Host "   - You have push access to the repository" -ForegroundColor Red
}
