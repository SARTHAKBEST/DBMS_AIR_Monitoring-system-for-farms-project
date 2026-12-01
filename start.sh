#!/usr/bin/env bash
# Mac/Linux version of 2_START_PROJECT.bat  -> then open http://localhost:8000
cd "$(dirname "$0")/backend"
python3 server.py
