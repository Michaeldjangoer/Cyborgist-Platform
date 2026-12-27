#!/usr/bin/env bash
# Build script used by Render. Exits on the first failing command.
set -o errexit

python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
