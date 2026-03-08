# 🔊 FPT.AI Voice - Text to Speech Tool

A modern Python GUI tool for converting text to speech using the FPT.AI TTS API.

## Features

- 🎤 **7 Vietnamese voices**: Ban Mai, Lan Nhi, Lê Minh, Mỹ An, Thu Minh, Gia Huy, Linh San
- ⚡ **Speed control**: -3 (slowest) to +3 (fastest)
- 📁 **MP3 / WAV** output format
- 🔑 **Multi API Key**: Add multiple keys for parallel processing (1 key = 1 thread)
- 🧩 **Smart chunking**: Long text auto-split into ≤80 char chunks for faster processing
- ▶ **Built-in audio player**: Play, pause, stop directly in the app
- 💾 **Save audio** to any location
- 📋 **Conversion history** with double-click to replay
- 🌙 **Dark theme** modern UI

## Requirements

- Python 3.x (Windows)
- `requests` library

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python fpt_tts.py
```

1. Get your API key from [console.fpt.ai](https://console.fpt.ai)
2. Add one or more API keys (more keys = faster parallel processing)
3. Select voice, speed, and format
4. Enter text and click "Chuyển đổi"

## API Reference

Uses [FPT.AI Speech API v5](https://fpt.ai/tts) (`POST https://api.fpt.ai/hmi/tts/v5`)

## License

MIT
