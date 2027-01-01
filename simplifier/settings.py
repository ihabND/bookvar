"""What can be set from outside. The demo and the Windows reader use it, for the full version the defaults are right."""
import os
from pathlib import Path

VERSION = "1.0.1"
DATA = Path(os.environ.get("DATA_FOLDER", "data"))
DICTIONARY = Path(os.environ.get("DICTIONARY_FOLDER", DATA / "wordnet"))
DEMO = os.environ.get("DEMO") == "1"  # the public demo: no AI, and visitors see all saved questions at once
NO_AI = DEMO or os.environ.get("NO_AI") == "1"  # only reads book files: no AI model, and no preparing of books
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
