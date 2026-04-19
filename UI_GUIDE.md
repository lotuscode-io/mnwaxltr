# mnwaxltr Web UI - Quick Start Guide

The mnwaxltr project now includes a modern web interface for easy manhwa translation!

## 🚀 Access the UI

The UI is now running and accessible at:

**http://localhost:3500**

## 📋 Services Status

All services are running successfully:

```
✓ Frontend (UI)     - http://localhost:3500
✓ API (Backend)     - http://localhost:8000
✓ PostgreSQL (DB)   - Port 5432 (healthy)
✓ Redis (Queue)     - Port 6379 (healthy)
✓ Celery Worker     - Processing tasks
```

## 🎨 UI Features

### 1. **Upload Page**
- Drag & drop or click to upload manhwa images
- Supports PNG, JPG, JPEG, WEBP formats
- Real-time image preview

### 2. **Translation Options**
- **Genre Selection**: Choose from Romance, Action, Fantasy, Comedy, or General
- **Text Removal**: Toggle original Korean text removal
- **Export Formats**: Select PNG, JPG, or WEBP output formats

### 3. **Processing Progress**
- Live progress tracking with visual indicators
- Four stages: Upload → OCR → Translation → Rendering
- Real-time status updates

### 4. **Results Display**
- View translated image preview
- Statistics: Regions detected, translated, processing time
- Download in multiple formats
- Export JSON data for further processing

## 📖 How to Use

### Basic Workflow

1. **Open Browser**: Navigate to http://localhost:3500

2. **Upload Image**:
   - Drag a manhwa page onto the upload area
   - Or click to browse and select a file

3. **Configure Options**:
   - Select the genre (affects translation style)
   - Choose whether to remove original text
   - Select output format(s)

4. **Process**:
   - Click "Start Processing"
   - Watch real-time progress updates

5. **Download**:
   - Preview the translated result
   - Download in your chosen format(s)
   - Optionally download JSON data

### Example Translation Styles by Genre

- **Romance**: Natural, emotional dialogue
  - "오빠... 저 기다렸어요" → "Oppa... I've been waiting for you"

- **Action**: Short, punchy translations
  - "공격하라!" → "Attack!"

- **Fantasy**: Consistent terminology for magic/items
  - "마법사 협회" → "Mage Guild"

- **Comedy**: Preserve humor and timing
  - Keeps wordplay and comedic timing intact

## 🛠️ Managing Services

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f frontend
docker-compose logs -f api
docker-compose logs -f worker
```

### Restart Services

```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart frontend
```

### Stop Services

```bash
# Stop all services
docker-compose down

# Stop but keep volumes (keeps database data)
docker-compose stop
```

### Start Services

```bash
# Start all services
docker-compose up -d

# Start specific service
docker-compose up -d frontend
```

## 🔧 Troubleshooting

### Frontend Not Loading

1. Check if container is running:
   ```bash
   docker-compose ps frontend
   ```

2. Check frontend logs:
   ```bash
   docker-compose logs frontend
   ```

3. Rebuild if needed:
   ```bash
   docker-compose build frontend
   docker-compose up -d frontend
   ```

### API Connection Issues

1. Verify API is healthy:
   ```bash
   curl http://localhost:8000/health
   ```

2. Check API logs:
   ```bash
   docker-compose logs api
   ```

3. Ensure CORS is configured (already set in `api/app.py`):
   ```python
   allow_origins=["http://localhost:5173", "http://localhost:3500"]
   ```

### Processing Fails or Times Out

1. Check worker logs:
   ```bash
   docker-compose logs worker
   ```

2. Verify Claude API key is set in `.env`:
   ```bash
   cat .env | grep CLAUDE_API_KEY
   ```

3. Ensure worker is running:
   ```bash
   docker-compose ps worker
   ```

### Port Conflicts

If port 3500 is already in use, edit `docker-compose.yml`:

```yaml
frontend:
  ports:
    - "3501:80"  # Change to 3501 or any available port
```

Then restart:
```bash
docker-compose up -d frontend
```

## 🎯 Advanced Usage

### Development Mode

To run frontend in development mode with hot reload:

```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

### Custom Glossaries

For series-specific terminology, create a JSON glossary:

```json
{
  "character_names": {
    "지훈": "Jihoon",
    "민아": "Mina"
  },
  "terms": {
    "오빠": "oppa",
    "언니": "unnie"
  }
}
```

Upload it through the UI options (feature can be added to UI).

### Batch Processing

For processing multiple pages, use the CLI or API:

```bash
# Via CLI
docker exec -it mnwaxltr-api mnwaxltr process ./manhwa/chapter1 --recursive

# Via API
curl -X POST http://localhost:8000/api/render/pipeline/complete \
  -H "Content-Type: application/json" \
  -d '{"page_path": "/app/uploads/page001.png", "genre": "romance"}'
```

## 📊 Architecture

```
┌─────────────────────────────────────────────┐
│           Browser (localhost:3500)          │
│              React + Vite UI                │
└──────────────────┬──────────────────────────┘
                   │ HTTP/API calls
┌──────────────────▼──────────────────────────┐
│         Nginx (Frontend Container)          │
│    Routes /api/* to API, /* to React        │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│       FastAPI (localhost:8000)              │
│     API endpoints for processing            │
└──────────────────┬──────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
┌────────────────┐   ┌────────────────┐
│   PostgreSQL   │   │     Redis      │
│   (Database)   │   │ (Task Queue)   │
└────────────────┘   └───────┬────────┘
                             │
                     ┌───────▼────────┐
                     │  Celery Worker │
                     │   (OCR/Trans)  │
                     └────────────────┘
```

## 🎓 Next Steps

1. **Try a test image**: Upload a Korean manhwa page
2. **Experiment with genres**: See how different genres affect translation
3. **Check the API docs**: Visit http://localhost:8000/docs
4. **Read the full guide**: See `examples/USAGE_EXAMPLES.md`
5. **Customize the UI**: Edit `frontend/src/` components

## 📚 Documentation

- **Frontend README**: `frontend/README.md`
- **Docker Setup**: `docker/README.md`
- **Usage Examples**: `examples/USAGE_EXAMPLES.md`
- **API Documentation**: http://localhost:8000/docs (Swagger UI)

## 🤝 Contributing

The UI is modular and easy to extend:

- Add new options in `TranslationOptions.jsx`
- Customize progress stages in `ProcessingProgress.jsx`
- Add download formats in `ResultDisplay.jsx`
- Modify styles in Tailwind config

---

**Enjoy translating manhwa with mnwaxltr!** 🎨📖✨
