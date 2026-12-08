"""Aísla archivos y sesiones del laboratorio HTTPS de la integración iOS."""
import os
from pathlib import Path

from laserena.settings import *  # noqa: F403

MEDIA_ROOT = Path(os.environ["SGR_IOS_MEDIA"])
