import os
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}

def download_file(url, save_path, headers=None):
    """Download a single file from url to save_path. Returns True on success."""
    try:
        r = requests.get(url, headers=headers or HEADERS, stream=True, timeout=30)
        if r.status_code == 200:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, 'wb') as f:
                f.write(r.content)
            return True
        else:
            print(f"[!] Failed (HTTP {r.status_code}): {url}")
            return False
    except Exception as e:
        print(f"[!] Download error: {e}")
        return False
