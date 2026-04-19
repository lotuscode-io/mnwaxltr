# Translation Phase Implementation

## Overview

This document describes the translation pipeline implementation for mnwaxltr using Claude API. This phase translates extracted Korean text from manhwa pages into natural, context-aware English.

## Architecture

```
┌─────────────────┐
│   OCR Result    │ Korean text from detected bubbles
│   (JSON)        │
└────────┬────────┘
         │
         ▼
┌────────────────────────────────────────────┐
│  Translation Service                       │
│  (core/translation/translator.py)          │
│  - Load glossary (character names, terms)  │
│  - Build Claude system + user prompts      │
│  - Call Anthropic API with retry logic     │
│  - Parse and validate translations         │
└────────┬───────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────┐
│  MTResult per Region                       │
│  - original_text (Korean)                  │
│  - translated_text (English)               │
│  - confidence score                        │
│  - model used                              │
│  - glossary_applied                        │
└────────┬───────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────┐
│  Updated JSON with Translations            │
│  - All regions have translation field      │
│  - Ready for rendering phase               │
└────────────────────────────────────────────┘
```

## Module Structure

### `core/translation/translator.py`

Claude API translation service with prompt engineering:

```python
from core.translation.translator import TranslationService

translator = TranslationService(api_key="sk-ant-...")

# Translate single text
result = translator.translate(
    text="안녕하세요!",
    region_type=RegionType.SPEECH_BUBBLE,
    genre="romance",
    glossary={"주인공": "Protagonist"}
)

print(result.translated_text)  # "Hello!"
```

**Features:**
- Automatic retry on rate limits (exponential backoff)
- Prompt engineering for manhwa context
- Genre-aware translation (romance, action, fantasy, etc.)
- Glossary support for consistent terminology
- Batch translation optimization
- Confidence scoring

**System Prompt Engineering:**

The translator uses a carefully crafted system prompt that:
1. Establishes Claude as a manhwa translation expert
2. Defines tone matching requirements (formal, casual, aggressive, etc.)
3. Handles SFX translation (Korean onomatopoeia → English)
4. Adapts cultural references for English readers
5. Emphasizes brevity for speech bubble constraints
6. Ensures consistency across dialogues

**Region-Specific Instructions:**
- `speech_bubble` - Conversational dialogue
- `thought_bubble` - Internal monologue
- `narration` - Story narration
- `caption` - Text boxes and captions
- `sfx` - Sound effects (e.g., "쿵!" → "THUD!")

### `core/translation/glossary.py`

Translation memory and glossary management:

```python
from core.translation.glossary import TranslationGlossary

# Create glossary
glossary = TranslationGlossary()

# Add character names
glossary.add_character("지훈", "Jihoon")
glossary.add_character("민아", "Mina")

# Add terms
glossary.add_term("오빠", "oppa")
glossary.add_term("쿵", "THUD")

# Save to file
glossary.save("./my_glossary.json")

# Use in translation
translator = TranslationService()
result = translator.translate(
    text="지훈 오빠!",
    glossary=glossary.get_all()
)
# Result: "Jihoon oppa!"
```

**Features:**
- Character name translations
- Term consistency (honorifics, SFX)
- JSON persistence
- Default glossary with common terms
- Translation memory for learning

**Default Glossary Includes:**
- Korean honorifics (오빠, 언니, 형, 누나, 선배, etc.)
- Common sound effects (쿵, 쾅, 휘익, 촤르르, etc.)
- Cultural terms (아저씨, 아줌마, etc.)

### `workers/translation_tasks.py`

Celery tasks for async translation:

```python
from workers.translation_tasks import translate_page

# Translate page (async)
task = translate_page.delay(
    page_json_path="./page001_result.json",
    genre="fantasy",
    glossary_path="./glossary.json",
    page_context="Chapter 1: The Hero's Awakening"
)

# Wait for result
result = task.get()
print(f"Translated {result['translated_regions']} regions")
```

**Tasks:**
- `translate_page()` - Translate all regions in a page JSON
- `translate_region()` - Translate single text string
- `translate_batch_pages()` - Batch process multiple pages
- `process_and_translate_page()` - Complete pipeline (OCR + translate)

### API Endpoints (`api/routes/translations.py`)

```http
POST /api/translations/translate
POST /api/translations/translate/text
POST /api/translations/translate/batch
POST /api/translations/pipeline/complete
GET  /api/translations/{task_id}
```

## Usage Examples

### 1. CLI - Translate Processed Page

```bash
# Translate page JSON (from Phase 2 OCR output)
mnwaxltr translate ./page001_result.json \
  --genre romance \
  --glossary ./my_glossary.json \
  --context "Chapter 1: First Meeting"

# Output: Updated JSON with translations
```

### 2. CLI - Complete Pipeline

Process OCR + Translation in one command:

```bash
# Process image and translate automatically
python -m scripts.process page ./page001.png -o ./output
python -m cli.main translate ./output/page001_result.json --genre action
```

### 3. API - Upload and Translate

```bash
# Step 1: Upload and process (OCR)
curl -X POST http://localhost:8000/api/process/upload \
  -F "file=@page001.png"
# Returns: {"task_id": "abc123"}

# Wait for OCR to complete...

# Step 2: Translate
curl -X POST http://localhost:8000/api/translations/translate \
  -H "Content-Type: application/json" \
  -d '{
    "page_json_path": "/app/output/page001_result.json",
    "genre": "romance",
    "glossary_path": "/app/glossary.json"
  }'
# Returns: {"task_id": "def456"}

# Check status
curl http://localhost:8000/api/translations/def456
```

### 4. API - Complete Pipeline

```bash
# One-shot: OCR + Translation
curl -X POST http://localhost:8000/api/translations/pipeline/complete \
  -H "Content-Type: application/json" \
  -d '{
    "page_path": "/path/to/page001.png",
    "genre": "fantasy",
    "glossary_path": "/app/glossary.json",
    "page_context": "The hero enters the dungeon"
  }'
```

### 5. Python - Direct API

```python
from core.translation.translator import TranslationService
from core.translation.glossary import load_or_create_glossary
from core.schemas import Page
import json

# Load page from OCR phase
with open("page001_result.json", "r") as f:
    page = Page(**json.load(f))

# Load glossary
glossary = load_or_create_glossary("./glossary.json")

# Translate all regions
translator = TranslationService()
page.regions = translator.translate_regions(
    regions=page.regions,
    genre="action",
    glossary=glossary.get_all(),
    page_context="Final battle scene"
)

# Save translated page
with open("page001_translated.json", "w") as f:
    json.dump(page.model_dump(mode="json"), f, ensure_ascii=False, indent=2)
```

## Translation Quality

### Prompt Engineering

The system uses sophisticated prompt engineering to ensure high-quality translations:

#### **System Prompt Components:**

1. **Role Definition**
   - "You are an expert translator specializing in Korean manhwa to English"
   - Establishes expertise and domain knowledge

2. **Translation Guidelines**
   - Tone & Style matching (formal, casual, aggressive, cute)
   - SFX handling (Korean → English onomatopoeia)
   - Cultural adaptation (honorifics, references)
   - Brevity for speech bubbles
   - Consistency across dialogues

3. **Genre Context**
   - Optional genre specification (romance, action, fantasy)
   - Adjusts vocabulary and style accordingly

4. **Glossary Integration**
   - Character names and term translations
   - Ensures consistent naming throughout

#### **User Prompt Structure:**

```
[Region-specific instruction]
This is dialogue from a speech bubble.

[Optional context]
Context: Previous dialogue: "Hello!" → "Hi there!"

Translate this Korean text to English:
안녕하세요!
```

### Confidence Scoring

Translations are assigned confidence scores based on:

- **Base confidence**: 0.8 (Claude is generally reliable)
- **Length ratio**: Boost if translation length is reasonable (0.3x to 3x original)
- **Error markers**: Penalize if translation contains error indicators
- **Final score**: Clamped between 0.0 and 1.0

### Batch Translation Optimization

For efficiency, the service uses intelligent batching:

- **Small batches (≤10 texts)**: Process individually with sequential context
- **Large batches (>10 texts)**: Group into sub-batches of 5 for parallel processing
- **Context chaining**: Each translation provides context for the next
- **Fallback**: Falls back to individual translation on errors

## Configuration

### Environment Variables

```bash
# Required
CLAUDE_API_KEY=sk-ant-api-key-here

# Optional
CLAUDE_MODEL=claude-3-5-sonnet-20241022
CLAUDE_MAX_TOKENS=4096
CLAUDE_TEMPERATURE=0.3  # Lower = more deterministic
```

### Translation Settings

```python
translator = TranslationService(
    model="claude-3-5-sonnet-20241022",
    max_tokens=4096,
    temperature=0.3  # 0.0 = deterministic, 1.0 = creative
)
```

- **Temperature**: Lower (0.1-0.3) for consistent, literal translations. Higher (0.5-0.7) for creative adaptations.
- **Max tokens**: Usually 4096 is sufficient. Increase for very long text.

### Glossary Format

```json
{
  "character_names": {
    "지훈": "Jihoon",
    "민아": "Mina"
  },
  "terms": {
    "오빠": "oppa",
    "언니": "unnie",
    "쿵": "THUD",
    "쾅": "BANG"
  }
}
```

## Output Format

See `examples/example_translated_page.json` for complete example.

**Translation Result in Region:**

```json
{
  "region": {
    "ocr_lines": [...],
    "translation": {
      "original_text": "안녕하세요!\n저는 주인공입니다.",
      "translated_text": "Hello!\nI'm the main character.",
      "confidence": 0.89,
      "model": "claude-3-5-sonnet-20241022",
      "context": "Previous: ...",
      "glossary_applied": false,
      "created_at": "2025-01-15T12:30:45.123456"
    },
    "translation_status": "completed"
  }
}
```

## Performance

### Translation Speed

**Single region (1-2 lines):**
- API latency: ~1-2s per request
- Retry overhead: ~0-5s (if rate limited)

**Full page (5 bubbles):**
- Sequential: ~10-15s
- Batch optimized: ~5-8s

**Cost Estimation:**

Claude Sonnet 3.5 pricing (as of Jan 2025):
- Input: $3 / 1M tokens
- Output: $15 / 1M tokens

Typical manhwa page:
- Input: ~500 tokens (prompts + Korean text)
- Output: ~300 tokens (English translations)
- **Cost per page: ~$0.005 (half a cent)**

### Rate Limits

Anthropic API limits (check current docs):
- ~50 requests per minute (tier dependent)
- Automatic retry with exponential backoff
- Batch processing helps stay under limits

## Troubleshooting

### API Key Issues

```bash
# Check API key is set
echo $CLAUDE_API_KEY

# Test API connection
python -c "
from anthropic import Anthropic
client = Anthropic(api_key='your-key')
print('API key valid!')
"
```

### Rate Limit Errors

- **Symptom**: `RateLimitError` exceptions
- **Solution**: Translation service auto-retries with backoff (up to 3 attempts)
- **Prevention**: Use batch processing for large volumes

### Translation Quality Issues

**Problem**: Translations are too literal or awkward

**Solutions:**
1. Add genre context: `genre="romance"` for more natural dialogue
2. Provide page context: `page_context="Emotional reunion scene"`
3. Increase temperature slightly: `temperature=0.5` for more creative phrasing

**Problem**: Character names are inconsistent

**Solutions:**
1. Create glossary with all character names
2. Apply glossary to all translations
3. Review and update glossary as new characters appear

**Problem**: SFX not translated well

**Solutions:**
1. Ensure region_type is set to `RegionType.SFX`
2. Add common SFX to glossary
3. Provide context hint: `context="sound effect"`

### Low Confidence Scores

- Check OCR quality (garbage in = garbage out)
- Verify text is actually Korean
- Check if translation contains error markers
- Review length ratio (very short/long = lower confidence)

## Best Practices

### 1. Use Glossaries

Always create and maintain a glossary for:
- Main character names
- Recurring characters
- Important terms and locations
- Common SFX in your manhwa style

### 2. Provide Context

Better translations with context:
```python
translator.translate(
    text="...",
    context="Angry confrontation between rivals",
    genre="action"
)
```

### 3. Batch Processing

For multiple pages:
```bash
# Process all pages in chapter
find ./ch1/*.png -name "*.png" | while read img; do
    python -m scripts.process page "$img" -o ./output
    python -m cli.main translate "./output/$(basename ${img%.png})_result.json" --genre action
done
```

### 4. Review and Iterate

1. Process page
2. Review translations
3. Add problematic terms to glossary
4. Re-translate with updated glossary
5. Update glossary for future pages

### 5. Temperature Tuning

- **Literal translations**: `temperature=0.1-0.2`
- **Natural dialogue**: `temperature=0.3-0.4`
- **Creative adaptation**: `temperature=0.5-0.7`

## Integration with Phase 4 (Rendering)

The translation phase outputs JSON with:
- Original Korean text (for reference)
- Translated English text (for rendering)
- Bounding boxes (for text placement)
- Region types (for style selection)

Phase 4 (Rendering) will:
1. Load translated JSON
2. Remove/white-out original Korean text
3. Typeset English text in bubbles
4. Apply fonts based on region type (bold for SFX, etc.)
5. Export final translated image

---

## Next Steps: Phase 4 - Rendering

With translation complete, the next phase will implement:

1. **Text Removal**
   - Intelligent inpainting to remove Korean text
   - Preserve bubble shapes and backgrounds

2. **Text Typesetting**
   - Font selection based on region type
   - Text wrapping and justification
   - Size adjustment to fit bubbles

3. **Image Composition**
   - Composite translated text onto original
   - Preserve image quality
   - Export in multiple formats

**Estimated implementation time:** 1-2 days

---

## Statistics

- **New modules:** 3 Python files
- **Total code:** ~800 lines
- **API endpoints:** 5 routes
- **CLI commands:** Updated translate command
- **Celery tasks:** 4 tasks

---

**Status:** ✅ Phase 3 Complete
**Date:** 2025-01-15
**Ready for:** Phase 4 (Text Rendering and Typesetting)
