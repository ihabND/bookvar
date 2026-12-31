"""What can be set from outside. The public demo uses all of it, at home the defaults are right."""
import os
from pathlib import Path

DATA = Path(os.environ.get("DATA_FOLDER", "data"))
DEMO = os.environ.get("DEMO") == "1"  # nothing can be changed and no AI model is used, only stored answers
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
