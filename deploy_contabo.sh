#!/bin/bash
# ==============================================================================
# AfrikLingo AI - Automated Contabo VPS Deployment Script (Ubuntu 20.04/22.04/24.04)
# ==============================================================================
set -e

echo "=========================================================="
echo "🚀 Starting AfrikLingo AI Setup on Contabo VPS..."
echo "=========================================================="

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
USER_NAME="$(whoami)"

# 1. Check & Configure Swap (Essential for Contabo VPS stability)
SWAP_EXISTS=$(swapon --show | wc -l)
if [ "$SWAP_EXISTS" -le 1 ]; then
    echo "⚙️ Creating 4GB Swap file to prevent Out-Of-Memory (OOM) kills on VPS..."
    sudo fallocate -l 4G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=4096
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "✅ 4GB Swap successfully enabled."
else
    echo "✅ Swap is already configured."
fi

# 2. Update System Packages & Install Audio/Build Dependencies
echo "📦 Installing system audio packages, ffmpeg, python3, nginx, and git..."
sudo apt-get update -y
sudo apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    ffmpeg \
    libsndfile1 \
    libsndfile1-dev \
    git \
    curl \
    nginx \
    build-essential \
    certbot \
    python3-certbot-nginx

# 3. Setup Python Virtual Environment
echo "🐍 Setting up Python Virtual Environment..."
cd "$APP_DIR"
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate

pip install --upgrade pip setuptools wheel

# 4. Install PyTorch CPU (saves ~2GB download & optimized for Contabo CPU)
echo "⚡ Installing CPU-optimized PyTorch..."
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# 5. Install Project Dependencies
echo "📚 Installing project requirements..."
pip install -r requirements.txt

# 6. Ensure Required Directories Exist
mkdir -p audio video models/kalabari_stt models/kalabari_tts models/kalabari_translation

# 7. Configure Environment File (.env)
if [ ! -f ".env" ]; then
    echo "📝 Creating .env from .env.example..."
    cp .env.example .env
fi

# 8. Setup Systemd Service for Auto-start & Crash-recovery
echo "⚙️ Configuring systemd service (/etc/systemd/system/afriklingo.service)..."
sudo tee /etc/systemd/system/afriklingo.service > /dev/null <<EOF
[Unit]
Description=AfrikLingo AI API Service
After=network.target

[Service]
User=$USER_NAME
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin:/usr/local/bin:/usr/bin:/bin"
EnvironmentFile=-$APP_DIR/.env
ExecStart=$APP_DIR/venv/bin/python main.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable afriklingo
sudo systemctl restart afriklingo

# 9. Setup Nginx Reverse Proxy
echo "🌐 Configuring Nginx reverse proxy..."
sudo tee /etc/nginx/sites-available/afriklingo > /dev/null <<'EOF'
server {
    listen 80;
    server_name _;

    client_max_body_size 50M;

    location / {
        proxy_pass http://127.0.0.1:7000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_connect_timeout 300s;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/afriklingo /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx

echo "=========================================================="
echo "🎉 AFRIKLINGO AI IS SUCCESSFULLY DEPLOYED!"
echo "=========================================================="
echo "API status: http://$(curl -s ifconfig.me)/"
echo "Kalabari endpoints: http://$(curl -s ifconfig.me)/speech/kalabari/status"
echo ""
echo "Manage service:"
echo "  sudo systemctl status afriklingo"
echo "  sudo journalctl -u afriklingo -f"
echo "  sudo systemctl restart afriklingo"
echo "=========================================================="
