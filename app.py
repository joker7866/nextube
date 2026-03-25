import os
import time
import json
import threading
from flask import Flask, request, jsonify, render_template, send_from_directory, Response
from flask_cors import CORS
import yt_dlp
import models
import scraper
from news_assistant import NewsAssistant

app = Flask(__name__)
CORS(app)

# Initialize DB on start
models.init_db()
product_scraper = scraper.ProductScraper()
news_assistant = NewsAssistant()

# Configuration
DOWNLOAD_FOLDER = os.path.join(os.getcwd(), 'downloads')
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# Use system PATH for ffmpeg in Docker/Linux, or hardcoded for local Windows
YT_DLP_PATH = r"C:\Users\kishore\Downloads\yt-dlp"
if os.path.exists(YT_DLP_PATH):
    FFMPEG_DIR = YT_DLP_PATH
else:
    FFMPEG_DIR = None # This will tell yt-dlp to find ffmpeg in system PATH

# Global progress storage
progress_map = {}

def progress_hook(d):
    url = d.get('info_dict', {}).get('original_url') or d.get('info_dict', {}).get('webpage_url')
    if not url:
        return
    if d['status'] == 'downloading':
        p = d.get('_percent_str', '0%').replace('%', '').strip()
        s = d.get('_speed_str', 'Unknown')
        progress_map[url] = {'percent': p, 'speed': s, 'status': 'Downloading'}
    elif d['status'] == 'finished':
        progress_map[url] = {'percent': '100', 'speed': 'Done', 'status': 'Processing...'}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.json
    url = data.get('url')
    
    if not url:
        return jsonify({'error': 'No URL provided'}), 400

    ydl_opts = {
        'ffmpeg_location': FFMPEG_DIR,
        'quiet': True,
        'no_warnings': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Use fallback for title and thumbnail
            title = info.get('title') or info.get('description', 'No Title')[:50]
            thumbnail = info.get('thumbnail') or info.get('thumbnails', [{}])[0].get('url', '')
            uploader = info.get('uploader') or info.get('user', {}).get('name') or info.get('webpage_url_domain', 'Unknown')
            duration = info.get('duration', 0)

            # Collect ALL video formats (including video-only HD streams)
            formats = []
            seen = set()  # deduplicate by resolution+ext
            
            for f in info.get('formats', []):
                vcodec = f.get('vcodec', 'none')
                acodec = f.get('acodec', 'none')
                height = f.get('height')
                width = f.get('width')
                ext = f.get('ext', '')
                
                # Skip audio-only streams
                if vcodec == 'none' and acodec != 'none':
                    continue
                # Skip formats without video dimensions
                if not height or not width:
                    continue
                # Skip very low quality
                if height < 144:
                    continue
                
                has_audio = acodec != 'none'
                res_label = f"{width}x{height}"
                dedup_key = f"{res_label}_{ext}"
                
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)
                
                # Determine quality label
                if height >= 2160:
                    quality = '4K Ultra HD'
                elif height >= 1440:
                    quality = '2K QHD'
                elif height >= 1080:
                    quality = '1080p Full HD'
                elif height >= 720:
                    quality = '720p HD'
                elif height >= 480:
                    quality = '480p SD'
                elif height >= 360:
                    quality = '360p'
                else:
                    quality = f'{height}p'
                
                formats.append({
                    'format_id': f.get('format_id'),
                    'ext': ext,
                    'resolution': res_label,
                    'quality': quality,
                    'height': height,
                    'filesize': f.get('filesize'),
                    'filesize_approx': f.get('filesize_approx'),
                    'has_audio': has_audio,
                    'note': f.get('format_note') or ''
                })

            # Sort by height descending (highest quality first)
            formats.sort(key=lambda x: (x.get('height', 0), x.get('filesize') or x.get('filesize_approx') or 0), reverse=True)

            return jsonify({
                'title': title,
                'thumbnail': thumbnail,
                'duration': duration,
                'formats': formats,
                'uploader': uploader,
                'id': info.get('id')
            })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download', methods=['POST'])
def download():
    data = request.json
    url = data.get('url')
    mode = data.get('mode', 'best') # best, audio, custom
    format_id = data.get('format_id')
    
    if not url:
        return jsonify({'error': 'No URL provided'}), 400

    # Reset progress for this URL
    progress_map[url] = {'percent': '0', 'speed': 'Starting...', 'status': 'Initializing'}

    def download_thread():
        ydl_opts = {
            'ffmpeg_location': FFMPEG_DIR,
            'progress_hooks': [progress_hook],
            'outtmpl': os.path.join(DOWNLOAD_FOLDER, '%(title)s.%(ext)s'),
            'noplaylist': True,
        }

        if mode == 'audio':
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            })
        elif mode == 'custom' and format_id:
            # Robust: try format+audio, then format alone, then best
            ydl_opts['format'] = f"{format_id}+bestaudio/{format_id}/bestvideo+bestaudio/best"
            ydl_opts['merge_output_format'] = 'mp4'
        else: # best
            ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best'
            ydl_opts['merge_output_format'] = 'mp4'

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)
                if mode == 'audio':
                    filename = os.path.splitext(filename)[0] + '.mp3'
                
                progress_map[url] = {
                    'percent': '100', 
                    'speed': 'Done', 
                    'status': 'Finished', 
                    'filename': os.path.basename(filename)
                }
        except Exception as e:
            progress_map[url] = {'error': str(e), 'status': 'Error'}

    thread = threading.Thread(target=download_thread)
    thread.start()
    
    return jsonify({'message': 'Download started'})

@app.route('/progress')
def progress():
    def generate():
        while True:
            yield f"data: {json.dumps(progress_map)}\n\n"
            time.sleep(1)
    return Response(generate(), mimetype='text/event-stream')

@app.route('/files/<filename>')
def serve_file(filename):
    return send_from_directory(DOWNLOAD_FOLDER, filename, as_attachment=True)

# --- Price Tracking Routes ---

@app.route('/track', methods=['POST'])
def track_product():
    data = request.json
    url = data.get('url')
    manual_price = data.get('manual_price')
    
    if not url:
        return jsonify({'error': 'No URL provided'}), 400
    
    try:
        product_info = product_scraper.scrape(url)
        
        # If manual price provided by user, use it
        if manual_price:
            product_info = product_info or {}
            product_info['price'] = float(manual_price)
            product_info['name'] = product_info.get('name', 'Product')
            product_info['site'] = product_info.get('site', 'Amazon' if 'amazon' in url.lower() else 'Flipkart')
            product_info['thumbnail'] = product_info.get('thumbnail', '')
        
        if not product_info:
            return jsonify({'error': 'Failed to access product page. Try entering price manually.'}), 500
        
        # If scraper says manual entry needed
        if product_info.get('manual_required') and not product_info.get('price'):
            return jsonify({
                'manual_required': True,
                'name': product_info.get('name', 'Product'),
                'site': product_info.get('site'),
                'message': 'Site blocked scraping. Please enter the current price manually.'
            }), 200
        
        if not product_info.get('price'):
            return jsonify({'error': 'Could not extract price. Please enter price manually.', 'manual_required': True}), 200
        
        product_id = models.add_product(
            product_info.get('name', 'Product'), 
            url, 
            product_info.get('site', 'Site'), 
            product_info['price'], 
            product_info.get('thumbnail', '')
        )
        
        if product_id:
            return jsonify({'success': True, 'product_id': product_id, 'info': product_info})
        else:
            return jsonify({'error': 'Product already being tracked'}), 400
    except Exception as e:
        return jsonify({'error': f"Server error: {str(e)}"}), 500

@app.route('/set_target', methods=['POST'])
def set_target():
    data = request.json
    product_id = data.get('product_id')
    target_price = data.get('target_price')
    if not product_id or target_price is None:
        return jsonify({'error': 'Missing data'}), 400
    
    models.set_target_price(product_id, target_price)
    return jsonify({'success': True})

@app.route('/export')
def export_csv():
    import csv
    import io
    from flask import make_response
    
    products = models.get_products()
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['ID', 'Name', 'URL', 'Site', 'Initial Price', 'Current Price', 'Target Price', 'Last Updated'])
    
    for p in products:
        cw.writerow([p['id'], p['name'], p['url'], p['site'], p['initial_price'], p['current_price'], p['target_price'], p['last_updated']])
        
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=price_history.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@app.route('/products', methods=['GET'])
def list_products():
    products = models.get_products()
    for p in products:
        p['history'] = models.get_history(p['id'])
        # Simple AI-like Discount Scoring
        if len(p['history']) > 1:
            avg_price = sum(h['price'] for h in p['history']) / len(p['history'])
            p['discount_score'] = round(((avg_price - p['current_price']) / avg_price) * 100, 1)
        else:
            p['discount_score'] = 0
            
    return jsonify(products)

@app.route('/update_all', methods=['POST'])
def update_all_prices():
    products = models.get_products()
    updates = []
    for p in products:
        new_info = product_scraper.scrape(p['url'])
        if new_info and new_info['price']:
            models.update_price(p['id'], new_info['price'])
            updates.append({'id': p['id'], 'new_price': new_info['price']})
    
    return jsonify({'updated': len(updates), 'details': updates})

# --- AI News Assistant Routes ---

@app.route('/news', methods=['GET'])
def get_news():
    category = request.args.get('category', 'India')
    news = news_assistant.get_news(category)
    return jsonify(news)

@app.route('/speak', methods=['POST'])
def speak_news():
    data = request.json
    text = data.get('text')
    lang = data.get('lang', 'hi')
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    
    filename = news_assistant.generate_audio(text, lang)
    return jsonify({'audio_url': f'/static/audio/{filename}'})

# --- Viral Trends & Script Finder Routes ---

@app.route('/trending', methods=['GET'])
def get_trending():
    query = request.args.get('query', 'General')
    # Mock trending data for demo purposes
    trends = [
        {
            'platform': 'Instagram',
            'title': f'Viral {query} Reel of the Day',
            'views': '2.4M',
            'url': 'https://instagram.com'
        },
        {
            'platform': 'YouTube',
            'title': f'Top Trending {query} Shorts',
            'views': '5.1M',
            'url': 'https://youtube.com'
        },
        {
            'platform': 'X.com',
            'title': f'Breaking {query} Discussion on X',
            'views': '850K',
            'url': 'https://x.com'
        }
    ]
    return jsonify(trends)

@app.route('/generate_script', methods=['POST'])
def generate_script():
    data = request.json
    category = data.get('query', 'General')
    
    # Advanced Template Engine for better scripts
    intro_opts = [
        f'Camera zooms in fast. Voiceover: "Stop scrolling if you care about {category}!"',
        f'Montage of fast-paced {category} clips. Voiceover: "The secret to 10x {category} outcomes is finally here."',
        f'Candid shot. Text overlay: "{category} Secrets EXPOSED." Voice: "Don\'t let them lie to you about {category}."'
    ]
    
    script = {
        'header': f'AI Viral Masterclass: {category.upper()}',
        'intro': intro_opts[len(category)%3],
        'hook': f'Wait until 0:04 mark. Screen freezes with a HUGE BOLD QUESTION: "Did you know that {category} actually started with one single mistake?"',
        'body': f'Visual cut to three rapid-fire tips. 1: Simplify your {category} workflow. 2: Focus on engagement over quality. 3: Use the leverage of AI to scale.',
        'outro': f'Call to Action: "Comment \'{category.lower()}\' for my secret PDF guide. Follow for more daily {category} gems!"'
    }
    return jsonify(script)

@app.route('/generate_hashtags', methods=['POST'])
def generate_hashtags():
    data = request.json
    category = data.get('query', 'Viral')
    clean_cat = category.replace(' ', '')
    tags = [
        f'#{clean_cat}', f'#{clean_cat}Tips', f'#{clean_cat}Life', 
        '#trending', '#viral', '#foryou', '#explores', '#aihacks',
        f'#{clean_cat}Viral', f'#{clean_cat}2024'
    ]
    return jsonify({'hashtags': tags})

if __name__ == '__main__':
    # Binding to 0.0.0.0:5000 inside the container
    app.run(host='0.0.0.0', port=5000, debug=True)
