# mnwaxltr

> AI-powered manhwa (Korean webtoon) translation pipeline

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**mnwaxltr** is an open-source tool that automates the translation of Korean manhwa (webtoons) into English. It uses computer vision to detect speech bubbles, PaddleOCR to extract Korean text, Claude API for natural translation, and intelligent typesetting to render translated text back into images.

## Features

- **Automatic Bubble Detection**: Uses OpenCV to identify speech bubbles and text regions
- **Korean OCR**: Powered by PaddleOCR for accurate Korean text extraction
- **AI Translation**: Claude API integration for natural, context-aware translations
- **Smart Typesetting**: Re-renders translated text with appropriate fonts and layouts
- **Review UI**: Web interface to adjust bubble regions and translations manually
- **CLI Tools**: Command-line interface for batch processing
- **API-First**: REST API for integration with other tools

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Upload    │────▶│  Detect     │────▶│  Extract    │
│   Image     │     │  Bubbles    │     │  Text (OCR) │
└─────────────┘     └─────────────┘     └─────────────┘
                                              │
                                              ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Export    │◀────│  Render     │◀────│  Translate  │
│   Final     │     │  Text       │     │  (Claude)   │
└─────────────┘     └─────────────┘     └─────────────┘
```

## Prerequisites

- **Python 3.11+**
- **Docker** or **Podman** (with Compose)
- **Claude API Key** (from [Anthropic](https://console.anthropic.com/))
- **WSL2** (if on Windows)

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/mnwaxltr.git
cd mnwaxltr
```

### 2. Set up environment variables

```bash
cp .env.example .env
# Edit .env and add your CLAUDE_API_KEY
```

### 3. Start services with Docker Compose

```bash
docker-compose up -d
```

This will start:
- **PostgreSQL** (port 5432)
- **Redis** (port 6379)
- **FastAPI API** (port 8000)
- **Worker** (background tasks)

### 4. Verify the service is running

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "mnwaxltr-api",
  "timestamp": "2025-01-15T12:00:00.000000"
}
```

## Development Setup (Local)

If you prefer to run without Docker:

### 1. Create a virtual environment

```bash
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start external services

```bash
# Start PostgreSQL and Redis via Docker only
docker-compose up -d postgres redis
```

### 4. Run the API server

```bash
uvicorn api.app:app --reload --host 0.0.0.0 --port 8000
```

## CLI Usage

Once installed, you can use the `mnwaxltr` CLI:

```bash
# Import images
mnwaxltr import-image ./manhwa_chapter_01.png

# Process (detect bubbles + OCR)
mnwaxltr process --all

# Translate with Claude
mnwaxltr translate --all

# Render translated text back into image
mnwaxltr render <image_id> -o ./output/

# Export final image
mnwaxltr export <image_id> -f png -o ./output/

# Check status
mnwaxltr status

# Start the web server
mnwaxltr serve --port 8000 --reload
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/ready` | Readiness check |
| POST | `/api/images/` | Upload manhwa image |
| GET | `/api/images/` | List all images |
| GET | `/api/images/{id}` | Get image details |
| POST | `/api/translations/process/{id}` | Start OCR + translation |
| GET | `/api/translations/{id}` | Get translation status |
| PATCH | `/api/translations/{id}/bubbles/{bid}` | Update bubble region/text |

## Project Structure

```
mnwaxltr/
├── api/                    # FastAPI backend
│   ├── app.py             # Main application
│   ├── routes/            # API endpoints
│   └── models/            # Database models
├── cli/                    # CLI tool (Typer)
│   └── main.py
├── core/                   # Core processing logic
│   ├── ocr.py             # PaddleOCR integration
│   ├── detection.py       # Bubble detection (OpenCV)
│   ├── translation.py     # Claude API client
│   └── renderer.py        # Text typesetting
├── workers/                # Celery/RQ background tasks
│   └── tasks.py
├── frontend/               # React + Vite reviewer UI
│   └── src/
├── docker/                 # Dockerfiles
│   ├── api.Dockerfile
│   └── worker.Dockerfile
├── tests/                  # Tests
├── docker-compose.yml      # Service orchestration
├── requirements.txt        # Python dependencies
└── pyproject.toml          # Project metadata
```

## Roadmap

- [x] Initial project scaffold
- [ ] Bubble detection with OpenCV
- [ ] PaddleOCR integration for Korean text
- [ ] Claude API translation client
- [ ] Text rendering and typesetting
- [ ] React reviewer UI
- [ ] Batch processing pipeline
- [ ] Export to multiple formats (PNG, PDF)
- [ ] Translation memory and glossary
- [ ] PyTorch-based segmentation (optional)

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) for Korean OCR
- [Anthropic Claude](https://www.anthropic.com/claude) for AI translation
- [FastAPI](https://fastapi.tiangolo.com/) for the web framework
- [OpenCV](https://opencv.org/) for image processing

---

**Note**: This is currently in early alpha. APIs and features are subject to change.
