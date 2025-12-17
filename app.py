import streamlit as st
import cloudscraper
from bs4 import BeautifulSoup
import pandas as pd
import time
import urllib.parse
import re
import difflib
import concurrent.futures
import random
import numpy as np
import io
import ssl

# --- CONFIG & CONSTANTS ---
MAX_WORKERS = 5  # Reduced for cloud environments to avoid rate limiting

# Extended User Agent list with more realistic browser signatures
USER_AGENTS = [
    # Chrome on Windows
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    # Chrome on Mac
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    # Firefox
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
    # Edge
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
    # Safari
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
]

# Browser configurations for cloudscraper
BROWSER_CONFIGS = [
    {'browser': 'chrome', 'platform': 'windows', 'desktop': True},
    {'browser': 'chrome', 'platform': 'darwin', 'desktop': True},
    {'browser': 'firefox', 'platform': 'windows', 'desktop': True},
    {'browser': 'firefox', 'platform': 'darwin', 'desktop': True},
]

def get_random_agent(): 
    return random.choice(USER_AGENTS)

def get_random_browser_config():
    return random.choice(BROWSER_CONFIGS)

def random_sleep(min_s=1.0, max_s=3.0): 
    """Increased delays for cloud environment to avoid rate limiting"""
    time.sleep(random.uniform(min_s, max_s))

def create_advanced_scraper():
    """
    Creates an advanced cloudscraper instance with anti-bot bypass features.
    Uses randomized browser fingerprints and proper headers.
    """
    browser_config = get_random_browser_config()
    
    scraper = cloudscraper.create_scraper(
        browser=browser_config,
        delay=random.uniform(2, 5),  # Random delay between requests
        interpreter='native',  # Use native JS interpreter
    )
    
    # Set realistic headers
    user_agent = get_random_agent()
    scraper.headers.update({
        'User-Agent': user_agent,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
        'sec-ch-ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    })
    
    return scraper

# --- ROBUST RETRY DECORATOR ---
def robust_retry(max_attempts=5, delay=3):
    """Enhanced retry decorator with exponential backoff"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        # Exponential backoff with jitter
                        wait_time = delay * (2 ** attempt) + random.uniform(0, 1)
                        time.sleep(wait_time)
            # Return empty list on failure for search functions
            return []
        return wrapper
    return decorator



# --- Helper for Robust Text Matching ---
def normalize_text(text):
    """
    Normalizes Turkish text to a simplified ASCII-like format.
    """
    if not text: return ""
    text = text.replace("İ", "i").replace("I", "i").lower()
    translation = str.maketrans({
        "ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c"
    })
    return text.translate(translation)

def is_fuzzy_match(query, text, threshold=0.8):
    """
    Checks if query is fuzzily contained in text using token-based matching.
    Handles typos and extra words efficiently.
    """
    norm_query = normalize_text(query)
    norm_text = normalize_text(text)
    
    # 1. Exact Containment (Fast Path)
    if norm_query in norm_text:
        return True
        
    # 2. Token Best Match (Robust Path)
    query_tokens = norm_query.split()
    text_tokens = norm_text.split()
    
    # If query is empty, it matches everything (shouldn't happen)
    if not query_tokens: return True
    if not text_tokens: return False
    
    matches = 0
    for q_token in query_tokens:
        best_token_score = 0.0
        for t_token in text_tokens:
            # Quick substring check for tokens
            if q_token in t_token: 
                best_token_score = 1.0
                break
            
            # Fuzzy check
            score = difflib.SequenceMatcher(None, q_token, t_token).ratio()
            if score > best_token_score:
                best_token_score = score
        
        if best_token_score >= threshold:
            matches += 1
            
    # Check if all tokens were reasonably matched
    return matches == len(query_tokens)

# --- Helper Functions ---

@st.cache_resource
def get_scraper():
    """Returns an advanced cloudscraper instance with anti-bot features."""
    return create_advanced_scraper()

def search_book(book_name, author_name, scraper, debug=False, debug_area=None, max_pages=1):
    """
    Searches for a book, optionally filtering by author, across multiple pages.
    """
    base_url = "https://www.nadirkitap.com/kitapara_sonuc.php"
    
    # IMPROVED SEARCH STRATEGY:
    # We include the author name in the search query. 
    search_term = f"{book_name} {author_name}" if author_name else book_name
    
    try:
        encoded_term = search_term.encode('iso-8859-9')
    except UnicodeEncodeError:
        encoded_term = search_term
        
    all_results = []
    
    # Initial request for page 1
    params = {'kelime': encoded_term, 'siralama': 'fiyatartan', 'sayfa': 1}
    
    try:
        # Retry mechanism for initial request
        for attempt in range(3):
            try:
                response = scraper.get(base_url, params=params, timeout=30)
                if response.status_code == 200:
                    break
            except Exception:
                if attempt == 2: raise
                time.sleep(2)
        
        if response.status_code != 200:
            if debug: st.warning(f"Sayfa 1 yüklenemedi: {response.status_code}")
            return []

        soup = BeautifulSoup(response.text, 'html.parser')
        products_on_page = soup.select('ul.product-list > li')
        
        if debug and debug_area and max_pages > 0: # Only show debug for first page if max_pages is 0 (shouldn't happen)
             with debug_area.expander(f"Debug: {book_name}"):
                 st.write(f"Bulunan Ürün Sayısı (Sayfa 1): {len(products_on_page)}")
                 st.write(f"Aranan Yazar: {author_name}")

        # Process products from page 1
        for product in products_on_page:
            try:
                # 1. Title & Link
                title_elem = product.select_one('h4.break-work > a')
                if not title_elem: continue
                title = title_elem.text.strip()
                link = title_elem['href']
                
                # --- Author Extraction & Filter ---
                author_elem = product.select_one('.product-list-right-top .col-md-8 > p')
                extracted_author = author_elem.text.strip() if author_elem else ""

                # --- FUZZY FILTER LOGIC ---
                product_text = product.get_text(" ", strip=True)
                
                if author_name:
                    if not is_fuzzy_match(author_name, product_text):
                        continue 

                # Fallback: Sometimes generic search returns totally irrelevant stuff.
                # Verify book name also matches fuzzily
                if not is_fuzzy_match(book_name, product_text):
                     continue

                # 2. Price Parsing (Robust)
                price_elem = product.select_one('.product-list-price') 
                if price_elem:
                    # Remove "old price" if it exists to get the current price
                    old_price = price_elem.select_one('.old-price')
                    if old_price:
                        old_price.decompose()
                        
                    raw_text = price_elem.get_text(separator=' ', strip=True)
                    # Extract purely the number part (e.g. "80,00 TL" -> "80,00")
                    # Regex for Turkish currency format: matches digits, dots/commas, then "TL" optionally
                    # We just look for the last valid number in the string
                    
                    # Clean up: "80,00 TL" -> "80,00"
                    clean_text = raw_text.replace('TL', '').strip()
                    # Handle "1.200,50" -> "1200.50"
                    # Step 1: Remove dots (thousands sep)
                    clean_text = clean_text.replace('.', '')
                    # Step 2: Replace comma with dot (decimal)
                    clean_text = clean_text.replace(',', '.')
                    
                    # Extract the last float-looking sequence
                    # e.g. "120.00 90.00" -> extract 90.00
                    matches = re.findall(r"[\d]+\.?\d*", clean_text)
                    if matches:
                        try:
                            price = float(matches[-1]) # Take the last one (current price)
                        except:
                            price = 0.0
                    else:
                        price = 0.0
                else:
                    price = 0.0

                # 3. Seller Name & Link
                seller_elem = product.select_one('a.seller-link')
                if seller_elem:
                    seller_name = seller_elem.text.strip()
                    seller_link = seller_elem['href']
                else:
                    seller_name = "Bilinmeyen Satıcı"
                    seller_link = "#"

                all_results.append({
                    'book_searched': book_name,
                    'title': title,
                    'author': extracted_author,
                    'price': price,
                    'seller': seller_name,
                    'link': link,
                    'seller_link': seller_link
                })
            except Exception as e:
                continue
        
        # Loop for subsequent pages (if max_pages > 1)
        for page in range(2, max_pages + 1):
            if debug and debug_area:
                st.write(f"Sayfa {page} taranıyor...")
                
            params['sayfa'] = page # Update page number
            
            try:
                # Retry mechanism for subsequent pages
                for attempt in range(3):
                    try:
                        response = scraper.get(base_url, params=params, timeout=30)
                        if response.status_code == 200:
                            break
                    except Exception:
                        if attempt == 2: raise
                        time.sleep(2)
                
                if response.status_code != 200:
                    if debug: st.warning(f"Sayfa {page} yüklenemedi: {response.status_code}")
                    continue

                soup = BeautifulSoup(response.text, 'html.parser')
                products_on_page = soup.select('ul.product-list > li')
                
                if not products_on_page:
                    # No more results
                    break
                
                for product in products_on_page:
                    try:
                        title_elem = product.select_one('h4.break-work > a')
                        if not title_elem: continue
                        title = title_elem.text.strip()
                        link = title_elem['href']
                        
                        author_elem = product.select_one('.product-list-right-top .col-md-8 > p')
                        extracted_author = author_elem.text.strip() if author_elem else ""

                        product_text = product.get_text(" ", strip=True)
                        
                        if author_name:
                            if not is_fuzzy_match(author_name, product_text):
                                continue 

                        if not is_fuzzy_match(book_name, product_text):
                             continue

                        price_elem = product.select_one('.product-list-price') 
                        if price_elem:
                            price_text = price_elem.text.replace('TL', '').replace('.', '').replace(',', '.').strip()
                            try:
                                price = float(price_text)
                            except:
                                price = 0.0
                        else:
                            price = 0.0

                        seller_elem = product.select_one('a.seller-link')
                        if seller_elem:
                            seller_name = seller_elem.text.strip()
                            seller_link = seller_elem['href']
                        else:
                            seller_name = "Bilinmeyen Satıcı"
                            seller_link = "#"

                        all_results.append({
                            'book_searched': book_name,
                            'title': title,
                            'author': extracted_author,
                            'price': price,
                            'seller': seller_name,
                            'link': link,
                            'seller_link': seller_link
                        })
                    except Exception as e:
                        continue
                
                # Be nice to the server
                time.sleep(0.5)
                
            except Exception as e:
                if debug: st.error(f"Sayfa {page} hatası: {e}")
                continue
            
    except Exception as e:
        if debug: st.error(f"Genel arama hatası: {e}")
        return []
            
    return all_results

def get_seller_id(seller_link):
    """Extracts seller ID from the seller profile link."""
    # Example: https://www.nadirkitap.com/efkar-sahaf-sahaf-kitap-evi-izmir-satici-492067.html
    match = re.search(r'satici-(\d+)', seller_link)
    if match:
        return match.group(1)
    return None

def search_seller_store(seller_id, book_name, author_name, scraper):
    """Searches for a specific book within a specific seller's store."""
    base_url = "https://www.nadirkitap.com/kitapara_sonuc.php"
    
    # Strategy 1: Search Book + Author (High Precision)
    queries_to_try = []
    if author_name:
        queries_to_try.append(f"{book_name} {author_name}")
    queries_to_try.append(book_name) # Strategy 2: Search just Book Name (Fallback)
    queries_to_try.append(book_name.split()[0]) # Extreme backup: just first word of title
    
    for search_term in queries_to_try:
        try:
            encoded_term = search_term.encode('iso-8859-9')
        except:
            encoded_term = search_term
            
        params = {'satici': seller_id, 'kelime': encoded_term, 'siralama': 'fiyatartan'}
        
        try:
            response = scraper.get(base_url, params=params, timeout=10)
            if response.status_code != 200: continue
            
            soup = BeautifulSoup(response.text, 'html.parser')
            products = soup.select('ul.product-list > li')
            
            # Use the first valid match
            for product in products:
                 try:
                    title_elem = product.select_one('h4.break-work > a')
                    if not title_elem: continue
                    title = title_elem.text.strip()
                    link = title_elem['href']
                    
                    product_text = product.get_text(" ", strip=True)
                    
                    # FUZZY Checks
                    if author_name:
                         if not is_fuzzy_match(author_name, product_text): continue
                    
                    if not is_fuzzy_match(book_name, product_text): continue

                    price_elem = product.select_one('.product-list-price') 
                    price = 0.0
                    if price_elem:
                        # Remove old price for discount handling
                        old_price = price_elem.select_one('.old-price')
                        if old_price: old_price.decompose()
                        
                        raw_text = price_elem.get_text(separator=' ', strip=True)
                        clean_text = raw_text.replace('TL', '').strip()
                        clean_text = clean_text.replace('.', '').replace(',', '.')
                        
                        matches = re.findall(r"[\d]+\.?\d*", clean_text)
                        if matches:
                            try: price = float(matches[-1]) 
                            except: pass
                    
                    return {
                        'book_searched': book_name,
                        'title': title,
                        'price': price,
                        'seller': 'FoundInStore',
                        'link': link,
                        'seller_link': '#'
                    }
                 except: continue
        except:
            pass
            
    return None

# --- HELPER: Parallel Wrapper ---
import concurrent.futures
import numpy as np
import cloudscraper
from ortools.sat.python import cp_model

# Define MAX_WORKERS for ThreadPoolExecutor
MAX_WORKERS = 5 # You can adjust this based on your system and network capabilities

def parallel_search_book(args):
    """Wrapper for search_book to be used in ThreadPool"""
    book, author, debug, max_pg = args
    # Create fresh advanced scraper for thread safety/rotation
    scraper = create_advanced_scraper()
    # Add initial delay to avoid overwhelming the server
    random_sleep(0.5, 1.5)
    return search_book(book, author, scraper, debug=debug, max_pages=max_pg)

def parallel_search_store(args):
    """Wrapper for seller store search"""
    sid, b, a = args
    scraper = create_advanced_scraper()
    # Add initial delay to avoid overwhelming the server
    random_sleep(0.5, 1.5)
    return search_seller_store(sid, b, a, scraper)

def optimize_cart(book_list_parsed, debug=False, gap_filling=True, prioritize_price=False, shipping_cost=60.0, use_ilp=False):
    
    # --- SCRAPING SETTINGS (ADAPTIVE) ---
    INITIAL_PAGES = 3      
    MAX_DEEP_PAGES = 12    
    COMMON_THRESHOLD = 50 
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    debug_area = st.empty()
    analysis_logs = [] 
    all_findings = []
    
    # --- PHASE 1: PARALLEL INITIAL SCAN ---
    status_text.text(f"🚀 Hızlandırılmış Tarama Başlatılıyor ({MAX_WORKERS} Kanal)...")
    
    # Prepare arguments for parallel execution
    tasks = [(b, a, debug, INITIAL_PAGES) for b, a in book_list_parsed]
    
    book_counts = {}
    rare_books = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_book = {executor.submit(parallel_search_book, t): t for t in tasks}
        
        completed_count = 0
        total_tasks = len(tasks)
        
        for future in concurrent.futures.as_completed(future_to_book):
            book_arg = future_to_book[future]
            completed_count += 1
            b_name = book_arg[0]
            
            try:
                findings = future.result()
                all_findings.extend(findings)
                
                count = len(findings)
                book_counts[b_name] = count
                
                # OUTLIER FILTERING
                if count > 5:
                    prices = [f['price'] for f in findings]
                    median_price = np.median(prices)
                    valid_findings = []
                    for f in findings:
                        if f['price'] >= (median_price * 0.15): 
                            valid_findings.append(f)
                    
                    if len(valid_findings) != count:
                        findings = valid_findings
                
                if count < COMMON_THRESHOLD:
                    rare_books.append((b_name, book_arg[1]))
                
                status_text.text(f"Taranıyor... {b_name} ({count} sonuç)")
                progress_bar.progress(completed_count / total_tasks * 0.4)
                
            except Exception as e:
                status_text.error(f"Hata ({b_name}): {e}")

    # --- PHASE 2: PARALLEL DEEP SCAN (Rare Only) ---
    if rare_books:
        status_text.info(f"Derin Tarama: {len(rare_books)} nadir kitap için ek sorgu yapılıyor...")
        deep_tasks = [(b, a, debug, MAX_DEEP_PAGES) for b, a in rare_books]
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_book = {executor.submit(parallel_search_book, t): t for t in deep_tasks}
            for future in concurrent.futures.as_completed(future_to_book):
                try:
                    res = future.result()
                    all_findings.extend(res)
                except: pass
        progress_bar.progress(0.6)
    
    # --- STEP 3: AGGREGATION & CLEANUP ---
    status_text.text("Veriler işleniyor ve kargo maliyetleri hesaplanıyor...")
    
    # Global Price Filter
    price_map = {}
    for f in all_findings:
        bn = f['book_searched']
        if bn not in price_map: price_map[bn] = []
        price_map[bn].append(f['price'])
        
    final_findings = []
    for f in all_findings:
        bn = f['book_searched']
        median = np.median(price_map[bn])
        if f['price'] >= (median * 0.1): 
            final_findings.append(f)
            
    # Rebuild map
    final_book_counts = {}
    seller_map = {}
    
    for item in final_findings:
        bn = item['book_searched']
        final_book_counts[bn] = final_book_counts.get(bn, 0) + 1
        
        seller = item['seller']
        if seller not in seller_map:
            seller_map[seller] = {'seller': seller, 'seller_link': item['seller_link'], 'books': {}, 'total_price': 0.0}
        
        book_key = item['book_searched']
        current = seller_map[seller]['books'].get(book_key)
        # Keep CHEAPEST copy per seller
        if current is None or item['price'] < current['price']:
            seller_map[seller]['books'][book_key] = item

    requested_books = set(b[0] for b in book_list_parsed)
    total_requested = len(requested_books)

    # --- ANCHOR STRATEGY ---
    current_max = 0
    if seller_map:
        current_max = max(len(v['books']) for v in seller_map.values())

    ANCHOR_THRESHOLD = 0.4 if prioritize_price else 0.8
    
    if current_max < (total_requested * ANCHOR_THRESHOLD):
        status_text.warning("Kapsamlı satıcı bulunamadı. Büyük mağazalar için 'Çapa Atılıyor'...")
        sorted_common = sorted(final_book_counts.items(), key=lambda x: -x[1])
        anchors = [x[0] for x in sorted_common[:2]]
        
        # Parallel Anchor Search
        anchor_tasks = []
        for anchor_book in anchors:
            author = next((a for b, a in book_list_parsed if b == anchor_book), "")
            anchor_tasks.append((anchor_book, author, debug, 15)) 
            
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futs = [executor.submit(parallel_search_book, t) for t in anchor_tasks]
            for f in concurrent.futures.as_completed(futs):
                res = f.result()
                for item in res:
                    seller = item['seller']
                    if seller not in seller_map:
                         seller_map[seller] = {'seller': seller, 'seller_link': item['seller_link'], 'books': {}, 'total_price': 0.0}
                    key = item['book_searched']
                    if key not in seller_map[seller]['books']:
                        seller_map[seller]['books'][key] = item

    # --- PREPARE CANDIDATES FOR GAP FILLING ---
    candidates = []
    for s_data in seller_map.values():
        if 0 < len(s_data['books']) < total_requested:
            rarity_score = 0
            for bn in s_data['books']:
                c = final_book_counts.get(bn, 100)
                rarity_score += (1000.0 / (c + 1))
            s_data['rarity_score'] = rarity_score
            candidates.append(s_data)
            
    candidates.sort(key=lambda x: (-x['rarity_score'], -len(x['books']), x['total_price']))
    
    # LIMIT GAP FILLING TO TOP 10 (User Request)
    GAP_LIMIT = 5 if prioritize_price else 10
    top_candidates = candidates[:GAP_LIMIT]
    
    if gap_filling and top_candidates:
        status_text.text(f"Mağaza İçi Arama: En iyi {len(top_candidates)} aday taranıyor (Paralel)...")
        
        # Build Gap Tasks
        gap_tasks = []
        for cand in top_candidates:
            missing = [b for b in requested_books if b not in cand['books']]
            sid = get_seller_id(cand['seller_link'])
            if not sid: continue
            
            for m_book in missing:
                author = next((a for b, a in book_list_parsed if b == m_book), "")
                gap_tasks.append((sid, m_book, author, cand['seller'])) 

        # Execute Parallel Gap Fill
        found_counter = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Map future to info
            fut_map = {executor.submit(parallel_search_store, (t[0], t[1], t[2])): t for t in gap_tasks}
            
            total_gap_ops = len(gap_tasks)
            done_ops = 0
            
            for future in concurrent.futures.as_completed(fut_map):
                done_ops += 1
                task_info = fut_map[future] 
                seller_name = task_info[3]
                
                try:
                    res = future.result()
                    if res:
                        target_seller = seller_map[seller_name]
                        res['seller'] = seller_name
                        res['seller_link'] = target_seller['seller_link']
                        target_seller['books'][task_info[1]] = res
                        found_counter += 1
                except: pass
                progress_bar.progress(0.6 + (done_ops / total_gap_ops * 0.3))
                
        if found_counter > 0:
            st.toast(f"Mağaza içi aramalarda {found_counter} yeni kitap bulundu!")

    # --- FINAL CALC & SORTING ---
    # Update Totals with Shipping Logic
    final_sellers = []
    for seller_data in seller_map.values():
        found = seller_data['books'].values()
        seller_data['found_count'] = len(found)
        price_sum = sum(b['price'] for b in found)
        # 1 Seller = 1 Shipping Fee (if active)
        seller_data['total_price_with_shipping'] = price_sum + shipping_cost
        seller_data['total_price'] = price_sum
        seller_data['missing_books'] = [b for b in requested_books if b not in seller_data['books']]
        final_sellers.append(seller_data)
        
    final_sellers.sort(key=lambda x: (-x['found_count'], x['total_price_with_shipping']))
    
    def solve_greedy_optimization(s_map, required_books, ship_fee):
        remaining = set(required_books)
        selected_bundles = []
        pool = {}
        for s_name, data in s_map.items(): pool[s_name] = set(data['books'].keys())

        while remaining:
            best_seller = None
            best_cover = set()
            
            # Simple Greedy Set Cover (Max Coverage First)
            # This is Heuristic.
            for s_name, s_books in pool.items():
                cover = s_books.intersection(remaining)
                if not cover: continue
                
                # Logic: Maximize Coverage
                if len(cover) > len(best_cover):
                    best_cover = cover
                    best_seller = s_name
                elif len(cover) == len(best_cover):
                    # Tie-break: Cheaper Marginal Cost
                    curr_cost = sum(s_map[s_name]['books'][b]['price'] for b in cover) + ship_fee
                    best_cost = sum(s_map[best_seller]['books'][b]['price'] for b in best_cover) + ship_fee
                    if curr_cost < best_cost:
                        best_seller = s_name
                        best_cover = cover

            if not best_seller: break
            
            bundle_books = []
            b_price = 0.0
            for bn in best_cover:
                bk = s_map[best_seller]['books'][bn]
                bundle_books.append(bk)
                b_price += bk['price']
            
            selected_bundles.append({
                'seller': best_seller,
                'seller_link': s_map[best_seller]['seller_link'],
                'books': bundle_books,
                'count': len(best_cover),
                'total_price': b_price,
                'shipping': ship_fee
            })
            remaining -= best_cover
            del pool[best_seller]
            
        return selected_bundles, remaining

    def solve_ilp_optimization(s_map, required_books, ship_fee, prioritize_price_flag):
        """Exact solution using Google OR-Tools CP-SAT Solver."""
        model = cp_model.CpModel()
        
        # 1. Variables
        x = {}
        y = {}
        all_sellers = list(s_map.keys())
        relevant_sellers = []
        for s in all_sellers:
            if any(b in required_books for b in s_map[s]['books']):
                relevant_sellers.append(s)
                x[s] = model.NewBoolVar(f"seller_{s}")
        
        for s in relevant_sellers:
            y[s] = {}
            for b in required_books:
                if b in s_map[s]['books']:
                     y[s][b] = model.NewBoolVar(f"buy_{s}_{b}")
                     
        # 2. Constraints
        # C1: Each book must be bought exactly once
        for b in required_books:
            potential_sellers = [s for s in relevant_sellers if b in y.get(s, {})]
            if not potential_sellers: continue 
            model.Add(sum(y[s][b] for s in potential_sellers) >= 1)
            
        # C2: Linking
        for s in relevant_sellers:
            for b, var in y.get(s, {}).items():
                model.Add(var <= x[s])
                
        # 3. Objective: Minimize Cost
        # If 'prioritize_price' is FALSE (Default), we prefer MAX COVERAGE (Fewest Sellers).
        # We achieve this by artificially inflating the Shipping Cost in the optimization model.
        # This makes opening a new seller remarkably expensive, forcing the solver to consolidate.
        
        effective_shipping_cost = ship_fee
        if not prioritize_price_flag:
            effective_shipping_cost = 5000.0 # Huge penalty to enforce "Least Number of Sellers"
            
        total_shipping = sum(x[s] for s in relevant_sellers) * int(effective_shipping_cost * 100)
        
        total_book_price = 0
        for s in relevant_sellers:
            for b, var in y.get(s, {}).items():
                price = s_map[s]['books'][b]['price']
                total_book_price += var * int(price * 100)
                
        model.Minimize(total_shipping + total_book_price)
        
        # 4. Solve
        solver = cp_model.CpSolver()
        status = solver.Solve(model)
        
        selected_bundles = []
        remaining_missing = []
        
        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            for s in relevant_sellers:
                if solver.Value(x[s]) == 1:
                    bundle_books = []
                    b_price = 0.0
                    bought_here_count = 0
                    for b, var in y.get(s, {}).items():
                        if solver.Value(var) == 1:
                            bk = s_map[s]['books'][b]
                            bundle_books.append(bk)
                            b_price += bk['price']
                            bought_here_count += 1
                    
                    if bought_here_count > 0:
                        selected_bundles.append({
                            'seller': s,
                            'seller_link': s_map[s]['seller_link'],
                            'books': bundle_books,
                            'count': bought_here_count,
                            'total_price': b_price,
                            'shipping': ship_fee # Store ACTUAL shipping for display, not the artificial one
                        })
            
            for b in required_books:
                if not any(b in s_map[s]['books'] for s in relevant_sellers):
                    remaining_missing.append(b)
        else:
            st.error("ILP Çözümü Başarısız. Greedy Yöntemine Geçiliyor...")
            return solve_greedy_optimization(s_map, required_books, ship_fee)
            
        return selected_bundles, remaining_missing

    if use_ilp:
        status_text.info("🧮 Google OR-Tools ile Kesin Çözüm Hesaplanıyor...")
        optimized_bundles, missing_after = solve_ilp_optimization(seller_map, [b[0] for b in book_list_parsed], shipping_cost, prioritize_price)
    else:
        status_text.info("⚡ Greedy (Açgözlü) Algoritma ile Hızlı Hesaplama Yapılıyor...")
        optimized_bundles, missing_after = solve_greedy_optimization(seller_map, [b[0] for b in book_list_parsed], shipping_cost)
    
    progress_bar.empty()
    status_text.success("Optimizasyon Tamamlandı!")

    # --- RESULTS & ANALYSIS UI ---
    
    # Sort sellers for ranking
    final_sellers.sort(key=lambda x: (-x['found_count'], x['total_price_with_shipping']))
    
    # TABS STRUCTURE
    tab_res, tab_vis, tab_exp = st.tabs(["📋 Sonuçlar", "� Satıcı Analizi", "📥 Dışa Aktar"])
    
    with tab_res:
        # 1. OPTIMIZED BUNDLE (Greedy Result)
        if optimized_bundles:
            st.subheader("� Önerilen Sepet (En Uygun Kombinasyon)")
            st.info(f"Tamamlanan Kitap: **{sum(b['count'] for b in optimized_bundles)}/{total_requested}** | Toplam Satıcı: **{len(optimized_bundles)}**")
            
            # Summary Metricss
            total_books_cost = sum(b['total_price'] for b in optimized_bundles)
            total_shipping = sum(b['shipping'] for b in optimized_bundles)
            grand_total = total_books_cost + total_shipping
            
            c1, c2, c3 = st.columns(3)
            c1.metric("Ürün Toplamı", f"{total_books_cost:.2f} TL")
            c2.metric("Kargo Toplamı", f"{total_shipping:.2f} TL")
            c3.metric("GENEL TOPLAM", f"{grand_total:.2f} TL")
            
            for i, bundle in enumerate(optimized_bundles, 1):
                with st.expander(f"Paket {i}: {bundle['seller']} ({bundle['count']} Kitap) - {bundle['total_price']:.2f} TL + {bundle['shipping']} TL Kargo", expanded=True):
                    # Link to Seller
                    st.markdown(f"🔗 [Satıcı Mağazasına Git]({bundle.get('seller_link', '#')})")
                    b_df = pd.DataFrame([{
                        "Kitap": b['title'], "Fiyat": f"{b['price']:.2f} TL", "Link": b['link']
                    } for b in bundle['books']])
                    
                    st.dataframe(
                        b_df, 
                        hide_index=True,
                        column_config={
                            "Link": st.column_config.LinkColumn(
                                "İlan Linki",
                                display_text="Ürüne Git"
                            )
                        }
                    )
            
            if missing_after:
                 st.error(f"⚠️ Bulunamayan Kitaplar: {', '.join(missing_after)}")
        else:
            st.warning("Uygun bir kombinasyon bulunamadı.")

        st.divider()
        
        # 2. TOP SELLERS (Individual)
        st.subheader("🏆 En İyi Tekil Satıcılar")
        st.caption("Eğer tek bir yerden almak isterseniz en iyi seçenekler:")
        
        for rank, seller in enumerate(final_sellers[:5], 1): # Top 5 Only
             with st.expander(f"#{rank} {seller['seller']} - {seller['found_count']} Kitap - {seller['total_price_with_shipping']:.2f} TL (Kargo Dahil)"):
                 st.markdown(f"🔗 [Mağazaya Git]({seller.get('seller_link', '#')})")
                 if seller['missing_books']:
                     st.warning(f"Eksikler: {', '.join(seller['missing_books'])}")
                 else:
                     st.success("Tam Set!")
                     
                 found_df = pd.DataFrame([{'Kitap': b['title'], 'Fiyat': f"{b['price']:.2f} TL", "Link": b['link']} for b in seller['books'].values()])
                 st.dataframe(
                        found_df,
                        hide_index=True,
                        column_config={
                            "Link": st.column_config.LinkColumn(
                                "İlan Linki", 
                                display_text="Ürüne Git"
                            )
                        }
                 )

    with tab_vis:
        st.subheader("📈 En Uygun Satıcıların Karşılaştırması")
        
        # Bar Chart: Top 10 Sellers Cost
        if final_sellers:
            top_10 = final_sellers[:10]
            chart_data = []
            for s in top_10:
                chart_data.append({
                    "Satıcı": s['seller'], 
                    "Toplam Maliyet": s['total_price_with_shipping'],
                    "Kitap Sayısı": s['found_count']
                })
            
            c_df = pd.DataFrame(chart_data)
            st.bar_chart(c_df, x="Satıcı", y="Toplam Maliyet", color="Kitap Sayısı")
            st.caption("Grafik: En iyi 10 satıcının toplam maliyeti (Kargo Dahil). Renk koyuluğu kitap sayısını gösterir.")

        st.divider()
        st.subheader("📊 Kitap Bazlı Fiyat Dağılımı")
        # Scatter Plot - Simplified
        # Only show books that are in our Request List?
        all_prices = []
        for f in final_findings:
             all_prices.append({"Kitap": f['book_searched'], "Fiyat": f['price']})
        
        if all_prices:
             p_df = pd.DataFrame(all_prices)
             st.scatter_chart(p_df, x="Kitap", y="Fiyat", size=10, color="Kitap")
             st.caption("Piyasadaki fiyat aralıkları (Noktalar her bir ilanı temsil eder)")

    with tab_exp:
        st.subheader("📥 İndir")
        
        # EXCEL/CSV - Results
        if optimized_bundles:
            export_rows = []
            for b_idx, bundle in enumerate(optimized_bundles, 1):
                for bk in bundle['books']:
                    export_rows.append({
                        "Kitap Adı": bk['title'],
                        "Yazar": bk.get('author', ''),
                        "Satıcı": bundle['seller'],
                        "Fiyat": bk['price'],
                        "Ürün Linki": bk['link']
                    })
            
            exp_df = pd.DataFrame(export_rows)
            # Ensure correct column order
            exp_df = exp_df[["Kitap Adı", "Yazar", "Satıcı", "Fiyat", "Ürün Linki"]]
            
            # 1. CSV Download
            csv = exp_df.to_csv(index=False).encode('utf-8-sig')
            
            # 2. Excel Download
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                exp_df.to_excel(writer, index=False, sheet_name='NadirSepeti')
            xlsx_data = output.getvalue()
            
            c_dl1, c_dl2 = st.columns(2)
            with c_dl1:
                st.download_button(
                    label="📄 Listeyi İndir (Excel)",
                    data=xlsx_data,
                    file_name="nadirkitap_sepetim.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            with c_dl2:
                st.download_button(
                    label="📄 Listeyi İndir (CSV)",
                    data=csv,
                    file_name="nadirkitap_sepetim.csv",
                    mime="text/csv",
                )

    return final_sellers


# --- 6. USER INTERFACE (Modern Design) ---

# HEADER & THEME TOGGLE
col_h1, col_h2 = st.columns([6, 1])
with col_h1:
    st.title("📚 NadirKitap Sepet Optimizasyonu")
    st.markdown("Bu araç, girdiğiniz kitap listesini tek tek arar ve kargo ücretinden tasarruf etmeniz için **en çok kitabı bulunduran ortak satıcıları** bulur.")
with col_h2:
    st.write("")
    is_dark_mode = st.toggle("🌙", value=False, help="Karanlık/Aydınlık Mod")

# CSS THEMES
css_light = """
    <style>
    /* Global */
    .stApp { background-color: #f1f3f6 !important; }
    
    /* Text Globals - Force Black in Light Mode */
    h1, h2, h3, h4, h5, h6, p, div, span, label, li, .stMarkdown, .stText {
        color: #1a1a1a !important;
    }
    
    /* Force Header Background to Light */
    header[data-testid="stHeader"] {
        background-color: #f1f3f6 !important;
    }
    
    /* Cards */
    .css-card {
        background-color: #ffffff;
        border: 1px solid #e0e0e0;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
        padding: 25px;
        border-radius: 12px;
        margin-bottom: 25px;
    }
    
    /* Input Fields */
    .stTextInput > div > div > input, .stNumberInput input, .stTextArea textarea {
        background-color: #ffffff !important;
        color: #000000 !important;
        -webkit-text-fill-color: #000000 !important;
        caret-color: #000000 !important;
        border: 1px solid #ddd;
    }
    
    /* Data Editor/Table */
    .stDataFrame { border: 1px solid #ccc; }
    div[data-testid="stDataEditor"] * { color: #111 !important;  }
    
    /* Expander */
    .streamlit-expanderHeader { color: #333 !important; background-color: #fff !important; }
    .streamlit-expanderContent { color: #333 !important; background-color: #fafafa !important; }
    
    /* Success/Info/Error Boxes Text */
    .stAlert div { color: #333 !important; }
    </style>
"""

css_dark = """
    <style>
    /* Global */
    .stApp { background-color: #121212 !important; }
    
    /* Text Globals - Force White in Dark Mode */
    h1, h2, h3, h4, h5, h6, p, div, span, label, li, .stMarkdown, .stText {
        color: #e0e0e0 !important;
    }
    
    /* Cards */
    .css-card {
        background-color: #1e1e1e;
        border: 1px solid #333;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        padding: 25px;
        border-radius: 12px;
        margin-bottom: 25px;
    }
    
    /* Input Fields */
    .stTextInput > div > div > input, .stNumberInput input, .stTextArea textarea {
        background-color: #2d2d2d !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        caret-color: #ffffff !important;
        border: 1px solid #444;
    }
    
    /* Data Editor/Table */
    .stDataFrame { border: 1px solid #444; }
    div[data-testid="stDataEditor"] * { color: #eee !important;  }
    
    /* Expander */
    .streamlit-expanderHeader { color: #eee !important; background-color: #2d2d2d !important; }
    .streamlit-expanderContent { color: #ddd !important; background-color: #1e1e1e !important; }
    
    /* Success/Info/Error Boxes Text */
    .stAlert div { color: #fff !important; }
    </style>
"""

# Common CSS (Buttons, Fonts)
css_common = """
<style>
    /* Fonts */
    h1, h2, h3 { font-family: 'Segoe UI', sans-serif; }
    
    /* Primary Action Button (Always Red) */
    .stButton > button {
        background-color: #b91c1c !important; 
        color: white !important;
        border-radius: 8px;
        height: 55px;
        font-size: 18px;
        font-weight: 600;
        border: none;
        box-shadow: 0 4px 6px rgba(185, 28, 28, 0.2);
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        background-color: #991b1b !important;
        box-shadow: 0 6px 8px rgba(185, 28, 28, 0.3);
        transform: translateY(-2px);
    }
    
    /* Inputs Styling Main */
    .stTextInput > div > div > input { border-radius: 8px; padding: 10px; }
    
    /* Hide Default Anchor Links */
    .css-15zrgzn {display: none}
</style>
"""

# Properties Injection
current_theme = css_dark if is_dark_mode else css_light
st.markdown(current_theme + css_common, unsafe_allow_html=True)

st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True) # Spacer

# --- CARD 1: BOOK LIST ---
with st.container():
    st.markdown('<div class="css-card">', unsafe_allow_html=True)
    st.subheader("📝 Kitap Listesi Oluştur")
    
    # Init Session State for Books
    if 'book_list' not in st.session_state:
        st.session_state.book_list = [{"Kitap Adı": "Şu Çılgın Türkler", "Yazar": "Turgut Özakman"}]

    # Input Form
    c_in1, c_in2, c_add = st.columns([3, 2, 1])
    with c_in1:
        new_book = st.text_input("Kitap Adı", placeholder="Örn: Simyacı", key="input_book")
    with c_in2:
        new_author = st.text_input("Yazar (İsteğe Bağlı)", placeholder="Örn: Paulo Coelho", key="input_author")
    with c_add:
        st.write("") # Spacer to align button
        st.write("")
        if st.button("➕ Ekle", key="add_btn"):
            if new_book:
                st.session_state.book_list.append({"Kitap Adı": new_book, "Yazar": new_author})
            else:
                st.toast("Lütfen kitap adı giriniz.")
    
    # --- Bulk Import Expander ---
    with st.expander("📂 Excel'den veya Listeden Toplu Ekle"):
        st.caption("Excel'den 'Kitap Adı' ve 'Yazar' sütunlarını kopyalayıp buraya yapıştırabilirsiniz.")
        bulk_text = st.text_area("Yapıştır (Her satıra bir kitap)", height=100, placeholder="Simyacı\tPaulo Coelho\n1984\tGeorge Orwell")
        if st.button("Toplu Ekle"):
            if bulk_text:
                added_count = 0
                for line in bulk_text.split('\n'):
                    if not line.strip(): continue
                    parts = line.split('\t')
                    if len(parts) >= 1:
                        b_name = parts[0].strip()
                        b_auth = parts[1].strip() if len(parts) > 1 else ""
                        if b_name:
                            st.session_state.book_list.append({"Kitap Adı": b_name, "Yazar": b_auth})
                            added_count += 1
                st.success(f"{added_count} kitap başarıyla eklendi!")
                time.sleep(1)
                st.rerun()

    st.markdown("---")
    
    # List Display (Data Editor)
    st.markdown(f"**🛒 Eklenen Kitaplar ({len(st.session_state.book_list)})**")
    
    if st.session_state.book_list:
        edited_df = st.data_editor(
            st.session_state.book_list,
            num_rows="dynamic",
            use_container_width=True,
            key="book_editor"
        )
         # Sync edits back to session state?
         # NOTE: st.data_editor does NOT automatically sync back to list if we passed a list. 
         # It returns the EDITED data. We should treat 'edited_df' as the source of truth for the SEARCH.
         # But for persistence across reruns (like adding new books), we need to update session_state.
         # Actually, mixing 'add button' and 'data editor' is complex in Streamlit.
         # Strategy: We use session_state.book_list to INTIALIZE the editor.
         # But the editor returns the current state.
         # If we Add via button, we append to list -> Rerun -> Editor updates.
         # If User edits table -> It returns new data -> ??? 
         # We need to capture the editor's output to use it for search.
    else:
        st.info("Listeniz boş. Yukarıdan kitap ekleyiniz.")
        edited_df = [] # Empty list fallback
        
    st.markdown('</div>', unsafe_allow_html=True) # End Card

# --- CARD 2: SETTINGS ---
with st.container():
    st.markdown('<div class="css-card">', unsafe_allow_html=True)
    st.subheader("⚙️ Optimizasyon Ayarları")
    
    c_set1, c_set2 = st.columns(2)
    
    with c_set1:
        algo_choice = st.radio(
            "Optimizasyon Yöntemi",
            ["Hızlı (Greedy)", "Kesin Çözüm (Google OR-Tools)"],
            index=0,
            horizontal=True,
            help="Hızlı yöntem ortalama iyi sonuç verir. Kesin çözüm matematiksel olarak en iyiyi garanti eder."
        )
        
        deep_search_active = st.toggle("Derin Tarama Aktif", value=True, help="Nadir kitaplar için 12 sayfaya kadar tarama yapar.")

    with c_set2:
        shipping_cost = st.number_input("Kargo Ücreti (TL)", min_value=0.0, value=65.0, step=5.0)
        
        prioritize_price = st.toggle("🔥 Sadece En Ucuzu Bul", value=False, help="Kargo ücretini önemseme, sadece en ucuz kitap fiyatına odaklan.")
    
    st.markdown('</div>', unsafe_allow_html=True) # End Card

# --- ACTION BUTTON ---
c_btn_cnt = st.container()
search_clicked = c_btn_cnt.button("En Uygun Satıcıları Bul 🚀", use_container_width=True)

if search_clicked:
    # Logic adapter
    # parsed_list comes from edited_df (which reflects st.data_editor)
    parsed_list = []
    
    # Check what edited_df is. It can be a list of dicts (if input was list) or DataFrame.
    # st.data_editor with list input returns list of dicts.
    source_data = []
    if isinstance(edited_df, list):
        source_data = edited_df
    elif isinstance(edited_df, pd.DataFrame):
        source_data = edited_df.to_dict('records')
    
    # Note: If user edited the table, 'edited_df' has the latest.
    # If user just added via button, 'st.session_state.book_list' has the latest 
    # BUT 'edited_df' should reflect it because it was initialized with it.
    
    for row in source_data:
        book = str(row.get("Kitap Adı", "")).strip()
        author = str(row.get("Yazar", "")).strip() 
        if book:
            parsed_list.append((book, author))
    
    if not parsed_list:
        st.warning("⚠️ Lütfen en az bir kitap ekleyiniz.")
    else:
        use_ilp = (algo_choice == "Kesin Çözüm (Google OR-Tools)")
        results = optimize_cart(parsed_list, debug=False, gap_filling=True, prioritize_price=prioritize_price, shipping_cost=shipping_cost, use_ilp=use_ilp)
        
        if not results:
             st.error("Sonuç bulunamadı.")

st.markdown("---")
st.caption("Not: Bu araç Nadirkitap.com verilerini kullanır. Resmi bir bağlantısı yoktur.")

