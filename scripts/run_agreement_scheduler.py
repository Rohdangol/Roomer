"""Run the agreement command without a console window from Windows Task Scheduler."""

import os
import sys
from pathlib import Path


project_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_dir))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
log_path = project_dir / "demo_assets" / "mid_defense" / "agreement_scheduler.log"
log_path.parent.mkdir(parents=True, exist_ok=True)

# pythonw.exe has no console streams; Django's command still needs writable output.
with log_path.open("a", encoding="utf-8") as log:
    sys.stdout = log
    sys.stderr = log
    import django
    from django.core.management import call_command

    django.setup()
    call_command("activate_scheduled_agreements")
