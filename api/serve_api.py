

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pathlib import Path
import json
import uvicorn
import webbrowser

# Create the FastAPI application
app = FastAPI(title="Atlas Retail API")

# Get the main project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Define the path of the stores JSON file
STORES_FILE = BASE_DIR / "data" / "source" / "clean" / "stores.json"


# Home page with links to available endpoints
@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <h1>Welcome to Atlas Retail API</h1>
    <a href="/stores">View Stores</a>
    <br><br>
    <a href="/docs">API Documentation</a>
    """


# GET endpoint to retrieve all stores
@app.get("/stores")
def get_stores():

    # Open the JSON file and read the stores data
    with open(STORES_FILE, "r", encoding="utf-8") as file:
        stores = json.load(file)

    # Return the stores as JSON response
    return stores


# Run the API and open the browser automatically
if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
