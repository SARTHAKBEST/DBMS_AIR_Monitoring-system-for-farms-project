#!/usr/bin/env bash
# Mac/Linux version of 1_SETUP_FIRST_TIME.bat
set -e
cd "$(dirname "$0")/frontend"
npm install
npm run build
cd ../backend
python3 -c "import config, database; database.init_db(); print('DEVICE_KEY for the ESP32 =', config.DEVICE_KEY)"
echo "Setup done. Put your OpenAI key in backend/.env (OPENAI_API_KEY=...), then run ./start.sh"
