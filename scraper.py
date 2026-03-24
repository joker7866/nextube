import re
import json
import requests
from bs4 import BeautifulSoup

class ProductScraper:
    """Multi-strategy product price scraper for Amazon India and Flipkart."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept-Language': 'en-IN,en;q=0.9,hi;q=0.8',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        })

    def clean_price(self, price_str):
        if not price_str:
            return None
        cleaned = re.sub(r'[^\d.]', '', str(price_str).replace(',', ''))
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except ValueError:
            return None

    def _extract_amazon(self, html, url):
        """Extract product data from Amazon HTML using multiple strategies."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # --- TITLE ---
        title = None
        for sel in ['#productTitle', 'h1 span.a-text-bold', 'h1']:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                title = el.get_text(strip=True)
                break
        
        # --- PRICE ---
        price = None
        # Strategy 1: Standard selectors
        for sel in ['span.a-price-whole', 'span.a-offscreen', '#priceblock_ourprice', '.priceToPay span.a-offscreen']:
            el = soup.select_one(sel)
            if el:
                price = self.clean_price(el.get_text())
                if price: break
        
        # Strategy 2: JSON-LD structured data
        if not price:
            for script in soup.select('script[type="application/ld+json"]'):
                try:
                    data = json.loads(script.string)
                    if isinstance(data, list): data = data[0]
                    offers = data.get('offers', data.get('Offers', {}))
                    if isinstance(offers, list): offers = offers[0]
                    p = offers.get('price') or offers.get('lowPrice')
                    if p:
                        price = self.clean_price(p)
                        if not title:
                            title = data.get('name')
                        break
                except: pass
        
        # Strategy 3: Regex scan entire HTML
        if not price:
            patterns = [
                r'"priceAmount"\s*:\s*"?([\d,.]+)"?',
                r'"price"\s*:\s*"?([\d,.]+)"?',
                r'data-a-color="price"[^>]*>.*?<span[^>]*>([\u20b9₹][\d,]+)',
            ]
            for pat in patterns:
                m = re.search(pat, html)
                if m:
                    price = self.clean_price(m.group(1))
                    if price: break

        # --- THUMBNAIL ---
        thumb = None
        img = soup.select_one('#landingImage') or soup.select_one('#imgBlkFront')
        if img:
            thumb = img.get('src') or img.get('data-old-hires')
        if not thumb:
            m = re.search(r'"large"\s*:\s*"(https://m\.media-amazon\.com/images/I/[^"]+)"', html)
            if m: thumb = m.group(1)

        return {
            'name': title or 'Amazon Product',
            'price': price,
            'thumbnail': thumb,
            'site': 'Amazon'
        }

    def _extract_flipkart(self, html, url):
        """Extract product data from Flipkart HTML."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # --- TITLE ---
        title = None
        for sel in ['span.B_NuCI', 'h1.yhB1nd span', 'h1 span']:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                title = el.get_text(strip=True)
                break
        
        # --- PRICE ---
        price = None
        for sel in ['div._30jeq3._16Jk6d', 'div._30jeq3', 'div._25b18c div._30jeq3']:
            el = soup.select_one(sel)
            if el:
                price = self.clean_price(el.get_text())
                if price: break
        
        # JSON-LD
        if not price:
            for script in soup.select('script[type="application/ld+json"]'):
                try:
                    data = json.loads(script.string)
                    if isinstance(data, list): data = data[0]
                    offers = data.get('offers', {})
                    if isinstance(offers, list): offers = offers[0]
                    p = offers.get('price') or offers.get('lowPrice')
                    if p:
                        price = self.clean_price(p)
                        if not title: title = data.get('name')
                        break
                except: pass
        
        # Regex fallback
        if not price:
            m = re.search(r'[\u20b9₹]\s?([\d,]{2,9})', html)
            if m: price = self.clean_price(m.group(1))

        # --- THUMBNAIL ---
        thumb = None
        img = soup.select_one('img._396cs4') or soup.select_one('img._2r_T1q')
        if img: thumb = img.get('src')

        return {
            'name': title or 'Flipkart Product',
            'price': price,
            'thumbnail': thumb,
            'site': 'Flipkart'
        }

    def _try_google_cache(self, url, site):
        """Use Google's webcache as a fallback to bypass CAPTCHA."""
        try:
            cache_url = f"https://webcache.googleusercontent.com/search?q=cache:{url}"
            r = self.session.get(cache_url, timeout=15)
            if r.status_code == 200 and len(r.text) > 10000:
                print(f"  [Google Cache] Successfully fetched cached version")
                if site == 'Amazon':
                    return self._extract_amazon(r.text, url)
                else:
                    return self._extract_flipkart(r.text, url)
        except Exception as e:
            print(f"  [Google Cache] Failed: {e}")
        return None

    def _try_direct(self, url, site):
        """Direct HTTP request with anti-bot headers."""
        try:
            r = self.session.get(url, timeout=15)
            if r.status_code == 200 and len(r.text) > 10000:
                print(f"  [Direct] Got {len(r.text)} bytes")
                if site == 'Amazon':
                    return self._extract_amazon(r.text, url)
                else:
                    return self._extract_flipkart(r.text, url)
            elif 'captcha' in r.text.lower() or len(r.text) < 10000:
                print(f"  [Direct] CAPTCHA detected ({len(r.text)} bytes)")
        except Exception as e:
            print(f"  [Direct] Failed: {e}")
        return None

    def _try_scrapling(self, url, site):
        """Use scrapling library as alternative."""
        try:
            from scrapling import StealthyFetcher
            fetcher = StealthyFetcher()
            r = fetcher.fetch(url)
            if r and len(r.text) > 10000:
                print(f"  [Scrapling] Got {len(r.text)} bytes")
                if site == 'Amazon':
                    return self._extract_amazon(r.text, url)
                else:
                    return self._extract_flipkart(r.text, url)
            else:
                print(f"  [Scrapling] Too small response ({len(r.text) if r else 0} bytes)")
        except Exception as e:
            print(f"  [Scrapling] Failed: {e}")
        return None

    def _manual_price_input(self, url, site):
        """Return a template for manual price entry when all scraping fails."""
        # Extract product name from URL
        name = 'Product'
        if site == 'Amazon':
            m = re.search(r'/([A-Z0-9]{10})', url)
            name = f'Amazon Product ({m.group(1)})' if m else 'Amazon Product'
        elif site == 'Flipkart':
            m = re.search(r'/([^/]+)/p/', url)
            name = m.group(1).replace('-', ' ').title() if m else 'Flipkart Product'
        
        return {
            'name': name,
            'price': None,
            'thumbnail': None,
            'site': site,
            'manual_required': True
        }

    def scrape(self, url):
        """Multi-strategy scraping with automatic fallback."""
        site = "Amazon" if "amazon" in url.lower() else "Flipkart" if "flipkart" in url.lower() else "Unknown"
        
        if site == "Unknown":
            return None
        
        print(f"\n[{site}] Starting multi-strategy scrape for: {url[:60]}...")
        
        # Strategy 1: Direct request
        print(f"[{site}] Strategy 1: Direct HTTP...")
        data = self._try_direct(url, site)
        if data and data.get('price'):
            data['url'] = url
            return data
        
        # Strategy 2: Scrapling (stealth browser)
        print(f"[{site}] Strategy 2: Scrapling stealth...")
        data = self._try_scrapling(url, site)
        if data and data.get('price'):
            data['url'] = url
            return data
        
        # Strategy 3: Google Cache
        print(f"[{site}] Strategy 3: Google Cache...")
        data = self._try_google_cache(url, site)
        if data and data.get('price'):
            data['url'] = url
            return data
        
        # All strategies failed - return template for manual entry
        print(f"[{site}] All strategies failed. Returning manual entry template.")
        data = self._manual_price_input(url, site)
        data['url'] = url
        return data


if __name__ == '__main__':
    scraper = ProductScraper()
    print(scraper.scrape("https://www.amazon.in/dp/B0CHX1W1XY"))
