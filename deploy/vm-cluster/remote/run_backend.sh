#!/usr/bin/env bash
cd /home/csgo/csgo-arena/backend
exec .venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 2 --timeout 60
