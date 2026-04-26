import os
import requests
import mysql.connector

# Settings
API_BASE_URL = "http://117.72.189.56:3001"
DOWNLOAD_DIR = "/Users/rocky/learning/code/python/shenxiu-music-ui/env_and_db/mp3_library"
DB_CONFIG = {
    'host': '127.0.0.1',
    'user': 'root',
    'password': '',
    'database': 'music_recommendation'
}

# Ensure download directory exists
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

def init_db():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Create tables if not exists
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Song (
            song_id BIGINT PRIMARY KEY,
            title VARCHAR(255),
            artist VARCHAR(255),
            album VARCHAR(255),
            duration INT,
            file_path VARCHAR(500),
            feature_vector BLOB
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Comment (
            comment_id INT AUTO_INCREMENT PRIMARY KEY,
            song_id BIGINT,
            content TEXT,
            FOREIGN KEY (song_id) REFERENCES Song(song_id)
        )
    ''')
    conn.commit()
    return conn, cursor

def get_hot_songs():
    print("Fetching personalized new songs...")
    # Fetching latest personalized songs which is commonly available without login
    resp = requests.get(f"{API_BASE_URL}/personalized/newsong?limit=10")
    if resp.status_code == 200:
        data = resp.json()
        return data.get('result', [])
    return []

def get_song_detail(song_id):
    resp = requests.get(f"{API_BASE_URL}/song/detail?ids={song_id}")
    if resp.status_code == 200:
        data = resp.json()
        songs = data.get('songs', [])
        if songs:
            song = songs[0]
            artist_name = ", ".join([ar['name'] for ar in song.get('ar', [])])
            return {
                'title': song.get('name'),
                'artist': artist_name,
                'album': song.get('al', {}).get('name', ''),
                'duration': int(song.get('dt', 0) / 1000)
            }
    return None

def get_song_comments(song_id):
    resp = requests.get(f"{API_BASE_URL}/comment/music?id={song_id}&limit=5")
    if resp.status_code == 200:
        data = resp.json()
        return [c['content'] for c in data.get('hotComments', [])[:5]]
    return []

def get_song_url(song_id):
    resp = requests.get(f"{API_BASE_URL}/song/url/v1?id={song_id}&level=standard")
    if resp.status_code == 200:
        data = resp.json()
        urls = data.get('data', [])
        if urls and urls[0].get('url'):
            # The API usually resolves mp3 urls but they could be VIP hidden
            return urls[0]['url']
    return None

def download_mp3(url, file_name):
    if not url: return None
    try:
        mp3_resp = requests.get(url, stream=True)
        if mp3_resp.status_code == 200:
            file_path = os.path.join(DOWNLOAD_DIR, file_name)
            with open(file_path, 'wb') as f:
                for chunk in mp3_resp.iter_content(chunk_size=1024):
                    if chunk:
                        f.write(chunk)
            return file_path
    except Exception as e:
        print(f"Error downloading {url}: {e}")
    return None

def main():
    print("Connecting to local MySQL...")
    conn, cursor = init_db()
    
    songs = get_hot_songs()
    for item in songs:
        song_id = item['id']
        meta = get_song_detail(song_id)
        if not meta:
            continue
            
        print(f"Processing: {meta['title']} - {meta['artist']}")
        
        # Check if already exists
        cursor.execute("SELECT song_id FROM Song WHERE song_id = %s", (song_id,))
        if cursor.fetchone():
            print(" Already in DB. Skipping.")
            continue
        
        # 1. Download MP3 Action
        mp3_url = get_song_url(song_id)
        file_path = ""
        if mp3_url:
            file_name = f"{song_id}_{meta['title']}.mp3".replace("/", "_")
            print(f" Downloading MP3...")
            downloaded = download_mp3(mp3_url, file_name)
            if downloaded:
                file_path = str(downloaded)
            else:
                print(" Failed to download MP3 (Might be VIP/Protected).")
        else:
             print(" No MP3 URL returned.")
             
        # 2. Save Metadata to MySQL
        try:
            cursor.execute(
                "INSERT INTO Song (song_id, title, artist, album, duration, file_path) VALUES (%s, %s, %s, %s, %s, %s)",
                (song_id, meta['title'], meta['artist'], meta['album'], meta['duration'], file_path)
            )
        except Exception as e:
            print("DB Insert Error:", e)
            continue
            
        # 3. Fetch Comments
        comments = get_song_comments(song_id)
        for content in comments:
            cursor.execute(
                "INSERT INTO Comment (song_id, content) VALUES (%s, %s)",
                (song_id, content)
            )
            
        conn.commit()
    
    cursor.close()
    conn.close()
    print("Crawling complete.")

if __name__ == "__main__":
    main()
