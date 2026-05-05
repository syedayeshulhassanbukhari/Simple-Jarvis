# Jarvis Local Assistant

Jarvis is a local voice assistant that uses Ollama, offline speech-to-text, and simple Windows actions.

## Requirements
- Windows 10 or 11
- Python 3.10+
- Ollama installed and running
- A Vosk model downloaded and extracted
- Microsoft Word installed (for the "open word" action)

## Setup
1. Create a virtual environment and install dependencies:
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt

2. Pull a small Ollama model suited for 6 GB VRAM, for example:
   $env:OLLAMA_MODELS = "D:\Datasets\Ollama\llama3.2  3B"
   ollama pull llama3.2:3b

3. Edit config.json and update:
   - vosk_model_path: path to the extracted Vosk model folder
   - ollama_model: change if you pulled a different model

## Run
python main.py

## Usage
- Press Enter to speak, or type a command
- Say "open word" or "open file explorer"
- Say "quit" to exit
