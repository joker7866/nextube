document.addEventListener('DOMContentLoaded', () => {
    const urlInput = document.getElementById('url-input');
    const analyzeBtn = document.getElementById('analyze-btn');
    const resultSection = document.getElementById('result-section');
    const progressSection = document.getElementById('progress-section');
    const dropZone = document.getElementById('drop-zone');
    const errorMsg = document.getElementById('error-msg');
    const themeToggle = document.getElementById('theme-toggle');

    // Tab Switcher
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.getAttribute('data-tab');
            tabBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            tabContents.forEach(content => {
                content.classList.add('hidden');
                if (content.id === `${tabId}-tab`) content.classList.remove('hidden');
            });
            
            if (tabId === 'tracker') loadProducts();
            if (tabId === 'news') loadNews();
            if (tabId === 'trends') resetTrends();
        });
    });

    const trackUrlInput = document.getElementById('track-url-input');
    const trackBtn = document.getElementById('track-btn');
    const productList = document.getElementById('product-list');

    trackBtn.addEventListener('click', async () => {
        const url = trackUrlInput.value.trim();
        if (!url) return;
        
        trackBtn.disabled = true;
        trackBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Analyzing Price...';
        
        try {
            const response = await fetch('/track', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            const data = await response.json();
            
            // If manual price entry needed
            if (data.manual_required) {
                const manualPrice = prompt(
                    `⚠️ ${data.message || 'Could not auto-detect price.'}\n\nProduct: ${data.name || 'Unknown'}\n\nPlease enter the current price (numbers only):`
                );
                
                if (manualPrice && !isNaN(manualPrice)) {
                    // Re-submit with manual price
                    const retryRes = await fetch('/track', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ url, manual_price: parseFloat(manualPrice) })
                    });
                    const retryData = await retryRes.json();
                    if (retryData.error) throw new Error(retryData.error);
                    loadProducts();
                    trackUrlInput.value = "";
                }
            } else if (data.error) {
                throw new Error(data.error);
            } else {
                loadProducts();
                trackUrlInput.value = "";
            }
        } catch (err) {
            alert(err.message);
        } finally {
            trackBtn.disabled = false;
            trackBtn.innerHTML = '<i class="fas fa-plus"></i> Track Product';
        }
    });

    async function loadProducts() {
        try {
            const response = await fetch('/products');
            const products = await response.json();
            renderProducts(products);
        } catch (err) {
            console.error("Failed to load products", err);
        }
    }

    function renderProducts(products) {
        productList.innerHTML = "";
        products.forEach((p, index) => {
            const card = document.createElement('div');
            card.className = 'glass-card product-card';
            card.style.animationDelay = `${index * 0.1}s`;
            
            const discountClass = p.discount_score > 5 ? 'pos' : p.discount_score < -5 ? 'neg' : '';
            const isDealHit = p.target_price && p.current_price <= p.target_price;
            
            card.innerHTML = `
                <div class="badge ${discountClass} ${isDealHit ? 'deal-hit' : ''}">
                    ${isDealHit ? '🎯 TARGET HIT!' : `${p.discount_score > 0 ? '↓' : '↑'} ${Math.abs(p.discount_score)}% Score`}
                </div>
                <img src="${p.thumbnail}" alt="product">
                <div class="p-info">
                    <h4>${p.name.substring(0, 50)}...</h4>
                    <div class="prices">
                        <span class="curr">₹${p.current_price}</span>
                        <span class="init">Start: ₹${p.initial_price}</span>
                    </div>
                    
                    <div class="target-section">
                        <span>Target: ₹</span>
                        <input type="number" class="target-input" id="target-${p.id}" value="${p.target_price || ''}" placeholder="00.00">
                        <button class="save-target-btn" onclick="saveTarget(${p.id})"><i class="fas fa-check"></i></button>
                    </div>

                    <div class="chart-container" style="height: 100px; margin-bottom: 1rem;">
                        <canvas id="chart-${p.id}"></canvas>
                    </div>
                    <a href="${p.url}" target="_blank" class="secondary-btn">View Deal</a>
                </div>
            `;
            productList.appendChild(card);
            
            renderChart(p);
        });
    }

    window.saveTarget = async (id) => {
        const val = document.getElementById(`target-${id}`).value;
        if (!val) return;
        
        try {
            await fetch('/set_target', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ product_id: id, target_price: parseFloat(val) })
            });
            loadProducts();
        } catch (err) { console.error(err); }
    };

    document.getElementById('refresh-all-btn').addEventListener('click', async () => {
        const btn = document.getElementById('refresh-all-btn');
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Refreshing...';
        btn.disabled = true;
        try {
            await fetch('/update_all', { method: 'POST' });
            loadProducts();
        } finally {
            btn.innerHTML = '<i class="fas fa-sync-alt"></i> Refresh All';
            btn.disabled = false;
        }
    });

    function renderChart(p) {
        const ctx = document.getElementById(`chart-${p.id}`).getContext('2d');
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: p.history.map(h => new Date(h.timestamp).toLocaleDateString()),
                datasets: [{
                    label: 'Price',
                    data: p.history.map(h => h.price),
                    borderColor: '#00d2ff',
                    backgroundColor: 'rgba(0, 210, 255, 0.1)',
                    fill: true,
                    tension: 0.4,
                    borderWidth: 2,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { display: false },
                    y: { display: false }
                }
            }
        });
    }

    let currentUrl = "";

    // Theme Toggle
    themeToggle.addEventListener('click', () => {
        document.body.classList.toggle('dark-mode');
        const isDark = document.body.classList.contains('dark-mode');
        themeToggle.innerHTML = isDark ? '<i class="fas fa-moon"></i>' : '<i class="fas fa-sun"></i>';
    });

    // Drag & Drop
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
    });

    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('drag-over');
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        const url = e.dataTransfer.getData('text/plain');
        if (url) {
            urlInput.value = url;
            analyzeUrl(url);
        }
    });

    analyzeBtn.addEventListener('click', () => {
        const url = urlInput.value.trim();
        if (url) analyzeUrl(url);
    });

    async function analyzeUrl(url) {
        currentUrl = url;
        errorMsg.textContent = "";
        analyzeBtn.disabled = true;
        analyzeBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Analyzing...';

        try {
            const response = await fetch('/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });

            const data = await response.json();
            if (data.error) throw new Error(data.error);

            displayResult(data);
        } catch (err) {
            errorMsg.textContent = "Error: " + err.message;
        } finally {
            analyzeBtn.disabled = false;
            analyzeBtn.innerHTML = '<i class="fas fa-search"></i> Analyze';
        }
    }

    function formatDuration(seconds) {
        const minutes = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${minutes}:${secs.toString().padStart(2, '0')}`;
    }

    let selectedFormatId = null;

    function displayResult(data) {
        resultSection.classList.remove('hidden');
        progressSection.classList.add('hidden');
        document.getElementById('thumbnail').src = data.thumbnail;
        document.getElementById('title').textContent = data.title;
        document.getElementById('uploader').innerHTML = `<i class="fas fa-user"></i> ${data.uploader}`;
        document.getElementById('duration').textContent = formatDuration(data.duration);

        const grid = document.getElementById('format-buttons');
        grid.innerHTML = "";
        
        // Sort: largest resolution first
        const sortedFormats = data.formats.sort((a, b) => {
            const resA = parseInt((a.resolution || '0').replace(/\D/g, ''));
            const resB = parseInt((b.resolution || '0').replace(/\D/g, ''));
            return resB - resA;
        });

        selectedFormatId = sortedFormats[0]?.format_id || null;

        sortedFormats.forEach((f, idx) => {
            const size = f.filesize ? (f.filesize / (1024 * 1024)).toFixed(1) + "MB" : (f.filesize_approx ? (f.filesize_approx / (1024 * 1024)).toFixed(1) + "MB" : "---");
            const isHD = f.height >= 720;
            const card = document.createElement('div');
            card.className = `format-card ${idx === 0 ? 'active' : ''} ${isHD ? 'hd' : ''}`;
            card.innerHTML = `
                ${isHD ? '<span class="hd-badge">HD</span>' : ''}
                <span class="res">${f.quality || f.resolution}</span>
                <span class="ext">${f.ext.toUpperCase()} • ${size}</span>
            `;
            card.onclick = () => {
                document.querySelectorAll('.format-card').forEach(c => c.classList.remove('active'));
                card.classList.add('active');
                selectedFormatId = f.format_id;
            };
            grid.appendChild(card);
        });

        // Setup download buttons
        document.getElementById('download-best-btn').onclick = () => startDownload('best');
        document.getElementById('music-mode-btn').onclick = () => startDownload('audio');
        document.getElementById('download-custom-btn').onclick = () => {
            if (!selectedFormatId) {
                errorMsg.textContent = "Please select a quality first.";
                return;
            }
            startDownload('custom', selectedFormatId);
        };
    }

    async function startDownload(mode, formatId = null) {
        resultSection.classList.add('hidden');
        progressSection.classList.remove('hidden');
        document.getElementById('download-complete').classList.add('hidden');
        errorMsg.textContent = "";
        document.getElementById('progress-status').textContent = "Starting download...";
        document.getElementById('progress-fill').style.width = "0%";
        document.getElementById('progress-percent').textContent = "0";
        
        try {
            const response = await fetch('/download', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: currentUrl, mode, format_id: formatId })
            });
            const data = await response.json();
            if (data.error) {
                errorMsg.textContent = "Error: " + data.error;
                progressSection.classList.add('hidden');
                resultSection.classList.remove('hidden');
                return;
            }
            listenToProgress();
        } catch (err) {
            errorMsg.textContent = "Download Error: " + err.message;
            progressSection.classList.add('hidden');
            resultSection.classList.remove('hidden');
        }
    }

    function listenToProgress() {
        const eventSource = new EventSource('/progress');
        const fill = document.getElementById('progress-fill');
        const percentText = document.getElementById('progress-percent');
        const speedText = document.getElementById('download-speed');
        const statusText = document.getElementById('progress-status');

        eventSource.onmessage = (event) => {
            const progressMap = JSON.parse(event.data);
            const progress = progressMap[currentUrl];

            if (progress) {
                if (progress.error) {
                    statusText.textContent = "Error: " + progress.error;
                    eventSource.close();
                    return;
                }

                statusText.textContent = progress.status;
                speedText.textContent = progress.speed;
                fill.style.width = progress.percent + "%";
                percentText.textContent = Math.round(progress.percent);

                if (progress.status === 'Finished') {
                    eventSource.close();
                    showDownloadLink(progress.filename);
                }
            }
        };

        eventSource.onerror = () => {
            eventSource.close();
        };
    }

    function showDownloadLink(filename) {
        const link = document.getElementById('download-link');
        const container = document.getElementById('download-complete');
        link.href = `/files/${encodeURIComponent(filename)}`;
        container.classList.remove('hidden');
    }

    // --- AI News Assistant Logic ---
    const newsList = document.getElementById('news-list');
    const catBtns = document.querySelectorAll('.cat-btn');
    const newsSearchInput = document.getElementById('news-search-input');
    const newsSearchBtn = document.getElementById('news-search-btn');
    const readAllBtn = document.getElementById('read-all-btn');
    const newsCountLabel = document.getElementById('news-count-label');
    let allNewsItems = [];

    async function loadNews(category = 'India') {
        newsList.innerHTML = `<div class="loader" style="grid-column:1/-1;text-align:center;padding:3rem;color:var(--text-muted);">
            <i class="fas fa-spinner fa-spin" style="font-size:2rem;color:var(--secondary)"></i>
            <p style="margin-top:1rem">Fetching latest ${category} news…</p>
        </div>`;
        if (readAllBtn) readAllBtn.style.display = 'none';
        try {
            const res = await fetch(`/news?category=${category}`);
            allNewsItems = await res.json();
            renderNews(allNewsItems);
        } catch (err) {
            newsList.innerHTML = '<p style="color:red;grid-column:1/-1;text-align:center">Failed to load news. Check your connection.</p>';
        }
    }

    // Category emoji map for placeholders
    const catIcons = { India:'🇮🇳', World:'🌍', Business:'📈', Sports:'⚽', Technology:'💻', Entertainment:'🎬', Health:'❤️' };
    let activeCat = 'India';

    function renderNews(items) {
        newsList.innerHTML = '';
        if (!items || items.length === 0) {
            newsList.innerHTML = '<p style="grid-column:1/-1;text-align:center;color:var(--text-muted)">No news found.</p>';
            return;
        }
        if (newsCountLabel) newsCountLabel.textContent = `${items.length} articles`;
        if (readAllBtn) readAllBtn.style.display = 'flex';

        items.forEach((item, index) => {
            const card = document.createElement('div');
            card.className = 'news-card glass-card';
            card.id = `news-${index}`;
            card.style.animationDelay = `${index * 0.06}s`;

            const imgHtml = item.image
                ? `<img class="news-card-img" src="${item.image}" alt="" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'">`
                  + `<div class="news-card-img-placeholder" style="display:none">${catIcons[activeCat] || '📰'}</div>`
                : `<div class="news-card-img-placeholder">${catIcons[activeCat] || '📰'}</div>`;

            card.innerHTML = `
                <span class="news-status-badge">🔊 SPEAKING</span>
                ${imgHtml}
                <div class="news-card-body">
                    <div class="news-card-source">
                        <span class="news-source-tag">${item.source || 'News'}</span>
                        <span class="news-time">${item.published}</span>
                    </div>
                    <h4>${item.title}</h4>
                    ${item.summary && item.summary !== item.title ? `<p class="news-summary">${item.summary}</p>` : ''}
                    <div class="news-card-footer">
                        <button class="news-speak-btn" onclick="speakText('${item.title.replace(/'/g, "\\'")}', document.getElementById('news-${index}'))">
                            <i class="fas fa-volume-up"></i> Listen
                        </button>
                        <a href="${item.link}" target="_blank" class="news-read-link" onclick="event.stopPropagation()">
                            Full Story <i class="fas fa-external-link-alt"></i>
                        </a>
                    </div>
                </div>
            `;
            newsList.appendChild(card);
        });
    }

    // --- Client-side search filter ---
    function filterNews(query) {
        if (!query.trim()) { renderNews(allNewsItems); return; }
        const q = query.toLowerCase();
        const filtered = allNewsItems.filter(n =>
            n.title.toLowerCase().includes(q) || (n.summary || '').toLowerCase().includes(q)
        );
        renderNews(filtered);
        if (newsCountLabel) newsCountLabel.textContent = `${filtered.length} results for "${query}"`;
    }

    if (newsSearchBtn) newsSearchBtn.onclick = () => filterNews(newsSearchInput?.value || '');
    if (newsSearchInput) {
        newsSearchInput.addEventListener('keydown', e => { if (e.key === 'Enter') filterNews(e.target.value); });
        newsSearchInput.addEventListener('input', e => { if (!e.target.value) renderNews(allNewsItems); });
    }

    // --- Audio engine ---
    let currentAudio = null;
    let currentCard = null;
    let readAllQueue = [];
    let readAllIndex = 0;
    let isReadingAll = false;

    window.speakText = async function(text, card) {
        // Stop any current audio
        if (currentAudio) {
            currentAudio.pause();
            currentAudio = null;
            if (currentCard) {
                currentCard.classList.remove('speaking');
            }
            if (currentCard === card && !isReadingAll) return; // toggle off
        }

        const activeLangBtn = document.querySelector('.lang-btn.active');
        const lang = activeLangBtn ? activeLangBtn.dataset.lang : 'hi';

        card.classList.add('speaking');
        currentCard = card;

        try {
            const res = await fetch('/speak', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text, lang })
            });
            const data = await res.json();
            if (!data.audio_url) throw new Error('No audio');

            currentAudio = new Audio(data.audio_url);
            currentAudio.onended = () => {
                card.classList.remove('speaking');
                currentAudio = null;
                currentCard = null;
                if (isReadingAll) playNextInQueue();
            };
            currentAudio.onerror = () => {
                card.classList.remove('speaking');
                currentAudio = null;
                currentCard = null;
            };
            currentAudio.play();
        } catch (err) {
            console.error('TTS Error:', err);
            card.classList.remove('speaking');
            currentCard = null;
        }
    };

    // --- Read All ---
    function playNextInQueue() {
        if (readAllIndex >= readAllQueue.length) {
            isReadingAll = false;
            if (readAllBtn) { readAllBtn.innerHTML = '<i class="fas fa-play-circle"></i> Read All Headlines'; }
            return;
        }
        const item = readAllQueue[readAllIndex];
        const card = document.getElementById(`news-${readAllIndex}`);
        readAllIndex++;
        if (card) speakText(item.title, card);
    }

    if (readAllBtn) {
        readAllBtn.onclick = () => {
            if (isReadingAll) {
                isReadingAll = false;
                if (currentAudio) { currentAudio.pause(); currentAudio = null; }
                if (currentCard) currentCard.classList.remove('speaking');
                readAllBtn.innerHTML = '<i class="fas fa-play-circle"></i> Read All Headlines';
            } else {
                isReadingAll = true;
                readAllQueue = [...allNewsItems];
                readAllIndex = 0;
                readAllBtn.innerHTML = '<i class="fas fa-stop-circle"></i> Stop Reading';
                playNextInQueue();
            }
        };
    }

    const langBtns = document.querySelectorAll('.lang-btn');
    langBtns.forEach(btn => {
        btn.onclick = () => {
            langBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        };
    });

    catBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            catBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            activeCat = btn.dataset.cat;
            if (newsSearchInput) newsSearchInput.value = '';
            loadNews(activeCat);
        });
    });

    // --- Viral Trends & Script Finder ---
    const trendsQuery = document.getElementById('trends-query');
    const mainSearchBtn = document.getElementById('main-search-btn');
    const trendsList = document.getElementById('trends-list');
    const scriptResult = document.getElementById('script-result');
    const actionCards = document.querySelectorAll('.action-card');

    function resetTrends() {
        if (trendsList) trendsList.innerHTML = "";
        if (scriptResult) scriptResult.classList.add('hidden');
    }

    if (mainSearchBtn) {
        mainSearchBtn.onclick = () => {
            document.getElementById('btn-find-videos').click();
        };
    }

    actionCards.forEach(card => {
        card.onclick = async () => {
            const type = card.dataset.type;
            const query = trendsQuery.value.trim() || 'Viral';
            
            card.classList.add('loading');
            resetTrends();

            try {
                if (type === 'video') {
                    const res = await fetch(`/trending?query=${query}`);
                    const trends = await res.json();
                    renderTrends(trends);
                } else if (type === 'script') {
                    const res = await fetch('/generate_script', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ query })
                    });
                    const script = await res.json();
                    renderScript(script);
                } else if (type === 'tags') {
                    const res = await fetch('/generate_hashtags', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ query })
                    });
                    const data = await res.json();
                    renderHashtags(data.hashtags);
                }
            } catch (err) { console.error(err); }
            finally { card.classList.remove('loading'); }
        };
    });

    function renderHashtags(tags) {
        trendsList.innerHTML = `<div class="hashtag-display"></div>`;
        const container = trendsList.querySelector('.hashtag-display');
        tags.forEach(tag => {
            const el = document.createElement('div');
            el.className = 'tag-btn';
            el.textContent = tag;
            el.onclick = () => {
                navigator.clipboard.writeText(tag);
                alert('Hashtag copied: ' + tag);
            };
            container.appendChild(el);
        });
    }

    function renderTrends(trends) {
        trendsList.innerHTML = "";
        scriptResult.classList.add('hidden');
        trends.forEach((t, i) => {
            const card = document.createElement('div');
            card.className = 'glass-card product-card';
            card.style.animationDelay = `${i * 0.1}s`;
            card.innerHTML = `
                <div class="badge pos">${t.platform}</div>
                <div style="font-size: 3rem; text-align: center; margin: 1.5rem 0; color: var(--secondary);">
                    <i class="fas fa-play-circle"></i>
                </div>
                <div class="p-info">
                    <h4 style="height: auto; margin-bottom: 0.5rem;">${t.title}</h4>
                    <p style="color: var(--secondary); font-weight: 700; margin-bottom: 1rem;">🔥 ${t.views} Views</p>
                    <a href="${t.url}" target="_blank" class="secondary-btn">Watch Viral Link</a>
                </div>
            `;
            trendsList.appendChild(card);
        });
    }

    function renderScript(s) {
        trendsList.innerHTML = "";
        scriptResult.classList.remove('hidden');
        scriptResult.innerHTML = `
            <div class="script-header">
                ${s.header}
                <button class="play-all-btn" onclick="playFullScript()"><i class="fas fa-play-circle"></i> Listen to Full Script</button>
            </div>
            <div class="script-section">
                <span class="script-label">Scene 1: Introduction <i class="fas fa-volume-up play-scene" onclick="speakText('${s.intro.replace(/'/g, "\\'")}', this.parentElement.parentElement)"></i></span>
                <div class="script-content">${s.intro}</div>
            </div>
            <div class="script-section">
                <span class="script-label">The Hook (High Engagement) <i class="fas fa-volume-up play-scene" onclick="speakText('${s.hook.replace(/'/g, "\\'")}', this.parentElement.parentElement)"></i></span>
                <div class="script-content">${s.hook}</div>
            </div>
            <div class="script-section">
                <span class="script-label">Main Content Area <i class="fas fa-volume-up play-scene" onclick="speakText('${s.body.replace(/'/g, "\\'")}', this.parentElement.parentElement)"></i></span>
                <div class="script-content">${s.body}</div>
            </div>
            <div class="script-section">
                <span class="script-label">End Screen & Call-to-Action <i class="fas fa-volume-up play-scene" onclick="speakText('${s.outro.replace(/'/g, "\\'")}', this.parentElement.parentElement)"></i></span>
                <div class="script-content">${s.outro}</div>
            </div>
        `;

        window.playFullScript = () => {
            const fullText = `${s.intro}. ${s.hook}. ${s.body}. ${s.outro}`;
            speakText(fullText, document.querySelector('.script-header'));
        };
    }
});
