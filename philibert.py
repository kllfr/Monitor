import requests
from bs4 import BeautifulSoup
import time
import random
import json
import os

# --- CONFIGURATION ---
WEBHOOK_URL = "https://discord.com/api/webhooks/1442491232751452190/EG1PLa_5jziCMq7HnXUGLkMCwFGC3d3siKNzCo7WkLbzHg4IyX7Hjm68_9W6kq6MJuOa"
URLS = [
    "https://www.philibertnet.com/fr/17215-one-piece-card-game",
    "https://www.philibertnet.com/fr/17214-one-piece-le-jeu-de-cartes"
]
CHECK_INTERVAL = 60 
HISTORY_FILE = "products_history.json"
PROXIES_FILE = "proxies.txt"

def send_discord_embed(name, status, url):
    """Envoie une notification riche sur Discord."""
    is_new = (status == "NEW")
    payload = {
        "embeds": [{
            "title": "✨ NOUVEAU PRODUIT DÉTECTÉ" if is_new else "🗑️ PRODUIT DISPARU",
            "description": f"**{name}**",
            "url": url,
            "color": 3066993 if is_new else 15158332,
            "footer": {"text": "Philibert Monitor One Piece"},
            "timestamp": time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        }]
    }
    try:
        requests.post(WEBHOOK_URL, json=payload, timeout=10)
    except:
        print("❌ Impossible de contacter Discord.")

def fetch_products(url, proxies_list):
    """Récupère les produits en combinant plusieurs méthodes de détection."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8"
    }
    
    # Gestion du Proxy
    proxy_config = None
    if proxies_list:
        p = random.choice(proxies_list)
        parts = p.split(':')
        if len(parts) == 4: # Format IP:Port:User:Pass
            f_proxy = f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
            proxy_config = {"http": f_proxy, "https": f_proxy}

    try:
        response = requests.get(url, headers=headers, proxies=proxy_config, timeout=20)
        if response.status_code != 200:
            print(f"⚠️ Erreur HTTP {response.status_code} sur {url}")
            return None
            
        soup = BeautifulSoup(response.text, 'html.parser')
        found = set()

        # MÉTHODE A : Recherche par la classe CSS officielle
        items = soup.find_all('a', class_='product-name')
        for item in items:
            title = item.get('title') or item.text.strip()
            if title:
                found.add(title.strip())

        # MÉTHODE B : Si 0 produits, on cherche tous les liens contenant 'one-piece' dans l'URL
        if not found:
            all_links = soup.find_all('a', href=True)
            for link in all_links:
                href = link.get('href', '').lower()
                title = link.get('title', '').strip()
                if title and 'one-piece' in href:
                    found.add(title)

        return found
    except Exception as e:
        print(f"⚠️ Erreur de connexion au site : {e}")
        return None

def monitor():
    print(f"🚀 Monitor One Piece lancé !")
    print(f"📂 Fichier d'historique : {HISTORY_FILE}")

    while True:
        # 1. On charge l'historique depuis le fichier JSON à chaque cycle
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    # Conversion des listes JSON en sets pour comparer
                    history = {k: set(v) for k, v in json.load(f).items()}
            except:
                history = {}
        else:
            history = {}

        # 2. On recharge la liste des proxies
        proxies = []
        if os.path.exists(PROXIES_FILE):
            with open(PROXIES_FILE, "r") as f:
                proxies = [l.strip() for l in f if l.strip()]

        print(f"\n--- 🔍 SCAN DU {time.strftime('%H:%M:%S')} ---")
        
        new_state_for_json = history.copy()

        for url in URLS:
            scanned_prods = fetch_products(url, proxies)
            
            # Sécurité : On ne fait rien si le scan a échoué (None) ou trouvé 0 (probablement un blocage)
            if scanned_prods:
                print(f"📦 Page : {url.split('/')[-1]} | {len(scanned_prods)} produits trouvés")
                
                # Liste détaillée dans la console
                for p in sorted(list(scanned_prods)):
                    print(f"  • {p}")

                # Comparaison avec ce que contient le FICHIER
                if url in history:
                    old_prods = history[url]
                    added = scanned_prods - old_prods
                    removed = old_prods - scanned_prods

                    for item in added:
                        print(f"✨ NOUVEAU DÉTECTÉ : {item}")
                        send_discord_embed(item, "NEW", url)
                    
                    for item in removed:
                        print(f"🗑️ DISPARU DÉTECTÉ : {item}")
                        send_discord_embed(item, "REMOVED", url)

                # On prépare la mise à jour des données
                new_state_for_json[url] = list(scanned_prods)
            else:
                print(f"⚠️ Scan ignoré pour {url.split('/')[-1]} (0 produits ou erreur proxy)")

        # 3. Sauvegarde systématique dans le fichier
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(new_state_for_json, f, indent=4, ensure_ascii=False)

        print(f"💤 Sommeil de {CHECK_INTERVAL}s...")
        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    monitor()
