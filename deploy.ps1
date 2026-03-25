# --- NexHub Deployment Script ---
# Run this in PowerShell $to$ deploy to your Ubuntu server: .\deploy.ps1

$USER = "kishore78"
$IP = "192.168.29.177"
$ZIP_FILE = "nexhub_v1.zip"
$PASSWORD = "joker7866"

Write-Host "🚀 Starting Deployment of NexHub AI Suite..." -ForegroundColor Cyan

# 1. Zip project files (if zip doesn't exist)
if (-Not (Test-Path $ZIP_FILE)) {
    Write-Host "📦 Creating deployment archive..."
    Get-ChildItem -Path . -Exclude "downloads","static/audio",".git","project-three.zip" | Compress-Archive -DestinationPath $ZIP_FILE -Update
}

# 2. Upload to server
Write-Host "📤 Uploading $ZIP_FILE to server ($IP)..."
scp $ZIP_FILE "$($USER)@$($IP):~/"

# 3. Setup on server
Write-Host "🛠️ Setting up project on Ubuntu server..."
# Using SSH to run commands
ssh "$($USER)@$($IP)" "
    # Install docker if missing
    if ! command -v docker &> /dev/null; then
        echo '📦 Installing Docker...'
        sudo apt-get update && sudo apt-get install -y docker.io docker-compose
    fi

    # Prep directory
    mkdir -p ~/nexhub && mv ~/$ZIP_FILE ~/nexhub/
    cd ~/nexhub
    
    # Unzip
    echo '📂 Extracting files...'
    unzip -o $ZIP_FILE
    
    # Run Docker
    echo '🚀 Starting Docker containers on port 5001...'
    sudo docker-compose up --build -d
    
    # Verify
    echo '✅ Deployment complete! Checking status...'
    sudo docker ps | grep nexhub
"

Write-Host "`n✨ Done! Your NexHub AI Suite is now running at http://$($IP):5001" -ForegroundColor Green
Write-Host "Use 'sudo docker-compose logs -f' on the server to see live logs."
