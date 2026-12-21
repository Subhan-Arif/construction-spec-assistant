
import os
from pathlib import Path
from dotenv import load_dotenv

# Locate the project directory
BASE_DIR = Path(__file__).resolve().parent

# Locate the .env file
ENV_FILE = BASE_DIR / ".env"

# Load environment variables
load_dotenv(dotenv_path=ENV_FILE)

# Read the Gemini API key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Validate required configuration
if not GEMINI_API_KEY:
    raise ValueError(
        f"GEMINI_API_KEY is missing. Checked: {ENV_FILE}"
    )

# PostgreSQL configuration
PGHOST = os.getenv("PGHOST", "127.0.0.1")
PGDATABASE = os.getenv("PGDATABASE", "construction_specs")
PGUSER = os.getenv("PGUSER", "postgres")
PGPASSWORD = os.getenv("PGPASSWORD")