# Signal Collector

A local signal collection app for foresight research. It collects articles, filters them using an LLM, and outputs structured Markdown analysis files to a local folder.

Pair it with Obsidian to view outputs organized by date.

App runs on claude-haiku-4-5-20251001 as a default and does the full analysis on claude-sonnet-4-6.

Note: If you have trouble stopping the process, it might be because it is processing a signal. It will stop once it is done.

## Setup Instructions
1. Add your Anthropic API key in the .env file
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create and configure `.env`:
   - Open `.env` and add: `ANTHROPIC_API_KEY=your-key-here`
4. Edit `config.yaml` to set your output path and sources if needed.
5. Run the application:
   ```bash
   cd "<your file location>\Signal Scanning Tool\signal-collector"
   uvicorn backend.main:app --reload
   ```
6. Open up your browser: http://localhost:8000
