
import requests
import subprocess
import time
from pathlib import Path

# Define project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Define API URL
url = "http://127.0.0.1:8000/stores"


# Start API server in the background
server = subprocess.Popen(
    ["python", "api/serve_api.py"],
    cwd=BASE_DIR
)


    # Wait until the API is ready
for i in range(10):
        try:
            response = requests.get(url, timeout=2)
            response.raise_for_status()
            break
        except requests.exceptions.ConnectionError:
            time.sleep(1) # Wait 1 second before trying again
else:
        raise Exception("API server could not start!")

# Extract stores data
stores = response.json()

print("Stores extracted successfully!")
print("Total stores:", len(stores))
