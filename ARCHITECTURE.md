# mnwaxltr Architecture

## Overview

**mnwaxltr** is designed as a modular, microservices-oriented pipeline for automated manhwa translation. The system follows a task-queue pattern with clear separation between API, processing logic, and background workers.

## System Design

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                         Frontend (React)                      │
│                    Vite + Tailwind + Konva.js                │
└────────────────────────┬─────────────────────────────────────┘
                         │ HTTP/REST
                         ▼
┌──────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │   Images     │  │ Translations │  │   Health     │       │
│  │   Routes     │  │   Routes     │  │   Routes     │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└────────────────────────┬─────────────────────────────────────┘
                         │ Task Queue (Redis/Celery)
                         ▼
┌──────────────────────────────────────────────────────────────┐
│                       Worker Processes                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │   Detect     │  │     OCR      │  │  Translate   │       │
│  │   Bubbles    │  │ (PaddleOCR)  │  │  (Claude)    │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
│  ┌──────────────┐                                            │
│  │   Render     │                                            │
│  │   Text       │                                            │
│  └──────────────┘                                            │
└──────────────────────────────────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────────┐
│                    Data Layer                                 │
│  ┌──────────────┐           ┌──────────────┐                │
│  │  PostgreSQL  │           │    Redis     │                │
│  │  (Metadata)  │           │   (Queue)    │                │
│  └──────────────┘           └──────────────┘                │
└──────────────────────────────────────────────────────────────┘
```

## Processing Pipeline

### Stage 1: Image Import

1. User uploads manhwa image via API or CLI
2. Image is validated (format, size, dimensions)
3. Stored in filesystem with unique ID
4. Metadata saved to PostgreSQL

### Stage 2: Bubble Detection

**Technology**: OpenCV + possibly PyTorch segmentation

**Process**:
1. Load image in grayscale
2. Apply preprocessing (denoise, contrast enhancement)
3. Detect contours and potential bubble regions
4. Filter by shape, size, and position heuristics
5. Extract bounding boxes for each bubble
6. Store bubble regions in database

**Algorithm Considerations**:
- Connected component analysis
- Contour detection with aspect ratio filtering
- Optional: Train a U-Net or Mask R-CNN for better accuracy

### Stage 3: Text Extraction (OCR)

**Technology**: PaddleOCR (Korean language pack)

**Process**:
1. For each detected bubble region
2. Crop the region from the original image
3. Run PaddleOCR in Korean mode
4. Extract text with confidence scores
5. Store original Korean text in database

**Optimization**:
- Batch multiple regions for parallel OCR
- CPU-only mode for deployment (GPU optional)
- Cache OCR results to avoid reprocessing

### Stage 4: Translation

**Technology**: Claude API (Sonnet 3.5)

**Process**:
1. Group text by context (same panel, same page)
2. Send batches to Claude API with system prompt:
   - Translate Korean to natural English
   - Preserve tone and cultural context
   - Apply glossary/translation memory if available
3. Store translations with original text mapping

**Prompt Engineering**:
- Include character glossary for consistency
- Provide genre context (romance, action, etc.)
- Request concise translations suitable for bubbles

### Stage 5: Text Rendering

**Technology**: Pillow + OpenCV

**Process**:
1. Calculate text layout for each bubble
2. Select appropriate font and size
3. Apply text wrapping and justification
4. Composite text onto the original image
5. Export final translated image

**Rendering Strategies**:
- White background overlay for clarity
- Font selection based on speech type (yelling, whisper, etc.)
- Preserve original bubble shapes

### Stage 6: Review and Export

**Frontend**: React + Konva.js

**Features**:
- Visual editor to adjust bubble regions
- Edit translations manually
- Re-run rendering with changes
- Export to PNG, JPG, or PDF

## Data Models

### Image

```python
class Image(Base):
    id: UUID
    filename: str
    path: str
    width: int
    height: int
    status: ImageStatus  # uploaded, processing, completed, failed
    created_at: datetime
    updated_at: datetime
```

### Bubble

```python
class Bubble(Base):
    id: UUID
    image_id: UUID  # FK to Image
    region: dict  # {"x": int, "y": int, "width": int, "height": int}
    original_text: str  # Korean
    translated_text: str  # English
    confidence: float
    status: BubbleStatus
    created_at: datetime
```

### TranslationJob

```python
class TranslationJob(Base):
    id: UUID
    image_id: UUID  # FK to Image
    status: JobStatus  # pending, running, completed, failed
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
```

## API Design

### REST Endpoints

```
POST   /api/images/              Upload image
GET    /api/images/              List images
GET    /api/images/{id}          Get image details
DELETE /api/images/{id}          Delete image

POST   /api/translations/process/{image_id}    Start processing
GET    /api/translations/{job_id}              Get job status
PATCH  /api/translations/{job_id}/bubbles/{bid} Update bubble

GET    /api/export/{image_id}    Export final image
```

## CLI Commands

```bash
mnwaxltr import-image <path>         # Import images
mnwaxltr process [--all | <id>]      # Run detection + OCR
mnwaxltr translate [--all | <id>]    # Translate text
mnwaxltr render <id>                 # Render final image
mnwaxltr export <id> -f <format>     # Export result
mnwaxltr status [<id>]               # Check status
mnwaxltr serve                       # Start API server
```

## Task Queue

**Technology**: Celery + Redis

**Task Types**:
- `tasks.detect_bubbles(image_id)`
- `tasks.extract_text(image_id)`
- `tasks.translate_bubbles(image_id)`
- `tasks.render_image(image_id)`

**Task Chaining**:
```python
chain(
    detect_bubbles.s(image_id),
    extract_text.s(),
    translate_bubbles.s(),
    render_image.s()
).apply_async()
```

## Configuration

Environment variables (`.env`):

```env
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
CLAUDE_API_KEY=sk-ant-...
OCR_USE_GPU=false
LOG_LEVEL=INFO
```

## Deployment

### Docker Compose (Development)

```bash
docker-compose up -d
```

Services:
- `postgres`: Database
- `redis`: Task queue
- `api`: FastAPI backend
- `worker`: Celery worker

### Production Considerations

- Use managed PostgreSQL (AWS RDS, etc.)
- Redis cluster for scalability
- Multiple worker instances for parallel processing
- Nginx reverse proxy for API
- Object storage (S3) for images

## Security

- API key authentication for Claude
- File upload validation (type, size)
- SQL injection prevention via ORM
- CORS configuration for frontend
- Environment variable secrets management

## Monitoring

- Health check endpoint: `/health`
- Readiness check: `/ready`
- Logging: structured JSON logs
- Metrics: Celery task stats via Flower
- Error tracking: Sentry integration (future)

## Extensibility

### Plugin System (Future)

- Custom bubble detection algorithms
- Alternative OCR engines
- Multiple translation providers
- Custom rendering styles

### API Integrations

- DeepL for translation comparison
- Google Cloud Vision for OCR fallback
- AWS Textract for complex layouts

---

**Status**: Draft v0.1.0
**Last Updated**: 2025-01-15
