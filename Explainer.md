**Read after README.md**

This is an exhibition project that visualises data from many different users.

Each participant downloads the project and processes their own Instagram feed locally on their device. The data is analysed and stored in a local library on the user’s computer.

**You can choose:**

* to keep all data local, using the project only to expose and reflect on your own feed
* or to share selected data to contribute to the collective visualisation shown in the exhibition

No data is automatically sent anywhere. Sharing is always optional.

**This file explains:**
* what each file in the folder does
* how the files work together
* how to run the system
* where to change settings to make it work on your own laptop

The folder you download is called Refraction. I suggest placing this folder on your Desktop, so it can be accessed quickly from the terminal later. Inside the Refraction folder there are 2  .md files, 3 .py files, and a folder called Visualisation.

* **README.md**
    Explains the exhibition project and its purpose.

* **explainer.md**
    Explains how to set up everything. (This is the file you are reading now.)

* **auto_fetch_firefox.py**
    Automatically opens Instagram in Firefox and, after the user logs in, downloads the feed as a local file.
    
* **bubble_analyzer.py**
    Handles the Instagram HTML file and the processing of the extracted data.
* **server.py**
    Analyses, processes, and categorises the captions extracted from the Instagram HTML file.
    
* **Visualisation folder**
    Processing folder, contains the processing file and the data folder with the font.

The 3.py files are doing all the “invisible” work. Here there is what each do and what you have to change in each one of them to make it work in your device.

## auto_fetch_firefox.py

This file is responsible for accessing Instagram. It opens Instagram in Firefox and waits for the user to log in. Once the feed is visible, it periodically refreshes the page and saves the feed as a local HTML file on the user’s computer. This file does not analyse or interpret data; it only collects the page. It then calls bubble_analyzer.py to process the saved HTML file. 

**You don’t have to change any of the contain in this file.**

**You can access it and run it in the following way through terminal:**
    
```bash
cd ~/Desktop/Refraction
python3 auto_fetch_firefox.py
```
**IMPORTANT** : You should not close neither the terminal not the firefox page as long as the program runs.

## server.py 

This file runs a local analysis server. It receives caption text from bubble_analyzer.py and analyses the language of each caption. It categorises the content and calculates sentiment, and tone, scores. The server does not access Instagram or store feed data itself; it only processes text sent to it and returns the results. 
**API KEY**
In order for this file to work you will have to create an API Key in an AI of your choice. This step is a bit different depending on which AI you choose to get a key from. After you obtain you key you do the following:

**Changes you have to do in this file:**

In server.py,  line 8 you will find:

```bash
client = OpenAI(api_key=“MY_API_KEY_HERE”)
```

Replace your actual API KEY where it writes MY_API_KEY_HERE

**You can access it and run it in the following way through terminal:**

```bash
cd ~/Desktop/Refraction
python3 -m uvicorn server:app --host 0.0.0.0 --port 8000
```

**IMPORTANT** : If you are planning to send your data to the exhibition don’t change the server prompts or else the visualisation of the data is not going to be accurate. You are free to test new prompts alone that works better and share them for future updates to the system.

## bubble_analyzer.py 

This file processes the Instagram feed saved by auto_fetch_firefox.py. It reads the local HTML file, extracts posts from the feed, and prepares the data for analysis. For each post, it sends the caption text to the local server for evaluation. The results are then saved as structured JSON files that are used by the visualisation. This file connects the collected feed to the analysis and the visuals.

**Changes you have to do in this  file:**

In bubble_analyzer.py, line 23 you will find:
```bash
    SERVER_BASE = "http://MY_NETWORK_IP_HERE:8000"
```
Replace MY_NETWORK_IP_HERE with your network IP address (the same address the server is running on).


**You can stop here but in case you want to send your libraries for the exhibition you can do the following steps:**

1. Add these config lines near the top (under your FASTAPI SERVER section)
```bash
VPS_UPLOAD_URL = "https://YOUR-VPS-DOMAIN.com/upload"   # you will set this later
VPS_TOKEN      = "PASTE_USER_TOKEN_HERE"                # per-user token (later)
VPS_TIMEOUT_S  = 60
```

2. Add this helper function anywhere above main()
```bash
def upload_library_to_vps(filepath: str) -> bool:
    """
    Uploads the whole JSONL library file to your VPS.
    Server should accept: POST /upload with multipart field name 'file'
    and Authorization: Bearer <token>.
    """
    if not VPS_UPLOAD_URL or "YOUR-VPS-DOMAIN" in VPS_UPLOAD_URL:
         Not configured yet; silently skip
        return False

    try:
        with open(filepath, "rb") as f:
            r = requests.post(
                VPS_UPLOAD_URL,
                headers={"Authorization": f"Bearer {VPS_TOKEN}"},
                files={"file": (Path(filepath).name, f, "application/jsonl")},
                timeout=VPS_TIMEOUT_S,
            )
        r.raise_for_status()
        return True
    except Exception as e:
        print(f”Error VPS upload failed: {e}")
        return False
```

3. Add these lines at the end of main() after you write bubble_history.jsonl

Right after:

```bash
with open("bubble_history.jsonl", "a", encoding="utf-8") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
```
print(f"\n Saved {len(records)} posts\n")

Add:

 ```bash
ok = upload_library_to_vps("bubble_history.jsonl")
if ok:
    print(“Cloud Uploaded bubble_history.jsonl to VPS")
 ```   
## Visualisation folder 

This folder contains the Processing sketch that visualises the data produced by the system. It reads the local JSON files generated by bubble_analyzer.py and turns them into visual elements. The data subfolder contains assets such as the font used by the sketch.

You do not need to change anything in this folder. 

To run the visualisation, download and install Processing, open the sketch file inside the Visualisation folder, and press Play. The visualisation will automatically read the bubble_history.jsonl file from the Refraction folder.

