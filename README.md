# NexHub AI Suite 🚀

A premium AI-powered personal assistant suite built with Flask.

## Features

- **📥 NexTube Downloader** — Download YouTube & social media videos in any quality (up to 4K/1080p HD) with a card-based quality picker
- **💰 NexTrack Price Tracker** — Track Amazon & Flipkart prices with AI discount alerts and price history charts
- **📰 AI News Personal Assistant** — Live India & World news with Hindi/English TTS voiceover, search, and "Read All" mode
- **🔥 Viral Trends & AI Script Finder** — Discover trending content, generate AI video scripts, and create viral hashtags

## Tech Stack

| Layer | Tech |
|-------|------|
| Backend | Python (Flask) |
| Downloader | yt-dlp + ffmpeg |
| News | feedparser + gTTS + deep-translator |
| Scraping | requests + BeautifulSoup + scrapling |
| Database | SQLite (via models.py) |
| Frontend | HTML5 + CSS3 (Glassmorphism) + Vanilla JS |

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Install ffmpeg
Download ffmpeg and place it in `C:\Users\<you>\Downloads\yt-dlp\ffmpeg.exe`  
Or update `FFMPEG_DIR` in `app.py`.

### 3. Run
```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Project Structure

```
project three/
├── app.py               # Flask routes
├── models.py            # SQLite database models
├── scraper.py           # Multi-strategy product price scraper
├── news_assistant.py    # RSS news + gTTS audio engine
├── templates/
│   └── index.html       # Single-page app
├── static/
│   ├── style.css        # Glassmorphic UI styles
│   └── script.js        # All client-side logic
├── downloads/           # Downloaded videos (gitignored)
├── static/audio/        # Generated TTS audio (gitignored)
└── requirements.txt
```

## Environment

Python 3.10+ recommended.
