# PDF to Audiobook Pipeline

A complete pipeline for converting PDF books into audiobooks using Claude API for OCR and Kokoro TTS for audio generation.

## Overview

This project consists of three main scripts that work together:

1. **`claudeOCR3.py`** - PDF to Markdown converter (OCR)
2. **`filterClaudeOCR3.py`** - Markdown cleaner for TTS optimization
3. **`run_koko_flexible.py`** - Text-to-Speech audio generator

## Requirements

### Python Dependencies
```bash
pip install anthropic PyPDF2
```

### For TTS (Kokoro)
- Download Kokoro TTS from [kokoro-tts repository](https://github.com/thewh1teagle/kokoro)
- Place the `kokoro-tts-main` directory somewhere accessible

### API Keys
```bash
export ANTHROPIC_API_KEY='your-api-key-here'
```

## Pipeline Workflow

### Step 1: PDF to Markdown (OCR)

**Script:** `claudeOCR3.py`

Converts PDF files to markdown using Claude's vision capabilities.

**Usage:**
```bash
python claudeOCR3.py <pdf_file> [output_file]
```

**Examples:**
```bash
# Basic usage (auto-generates output filename)
python claudeOCR3.py my_book.pdf

# Specify output file
python claudeOCR3.py my_book.pdf my_book_output.md
```

**Features:**
- Processes PDFs page-by-page (avoids rate limits)
- **Resume capability** - automatically skips already processed pages
- Real-time writing to output file
- Handles rate limiting with exponential backoff (5min → 10min → 20min → 40min → 80min)
- Logs content-filtered pages separately
- Preserves formatting, footnotes, and special characters
- Cost tracking (estimates API usage)

**Output:**
- `{filename}_output.md` - The converted markdown file
- `{filename}_content_blocked.log` - Log of any pages blocked by content filtering

**Key Parameters (edit in script if needed):**
- `start_page=1` - First page number for labeling
- `end_page=None` - Last page to process (None = all pages)
- `page_marker_style="bracket"` - Page markers: bracket/comment/heading
- `footnote_style="standard"` - Footnote format: standard/inline/endnotes
- `delay_between_pages=1.0` - Delay between API calls (seconds)

**Estimated Cost:**
- ~$0.003 per 1K input tokens
- ~$0.015 per 1K output tokens
- Typical: ~$2-5 per 100-page book

---

### Step 2: Clean Markdown for TTS

**Script:** `filterClaudeOCR3.py`

Cleans OCR output to make it TTS-friendly.

**Usage:**
```bash
# Edit the script to set your input/output files
python filterClaudeOCR3.py
```

**Configuration (edit these lines in the script):**
```python
input_file = "your_book_output.md"
output_file = "your_book_cleaned.md"
```

**What it removes:**
- Page markers `[Page X]`
- Markdown tables
- Figure references and captions
- Bold/italic asterisks (keeps text)
- Redundant headers
- Footnote definitions (keeps inline citations)
- Markdown headers (# symbols)
- Reference markers: (C.2), (XII:40), etc.
- Unicode special characters (normalizes to ASCII)
- Brackets from transliterations
- Excessive whitespace

**Output:**
- A clean text file optimized for TTS
- Statistics showing reduction percentage

---

### Step 3: Generate Audiobook

**Script:** `run_koko_flexible.py`

Converts cleaned markdown to audio files using Kokoro TTS.

**Usage:**
```bash
python run_koko_flexible.py <markdown_file> [kokoro_directory]
```

**Examples:**
```bash
# Using default Kokoro directory
python run_koko_flexible.py my_book_cleaned.md

# Specify Kokoro location
python run_koko_flexible.py my_book_cleaned.md /path/to/kokoro-tts-main
```

**Default Kokoro Directory:**
```
/Users/tanval/Desktop/Programming projects/translatingBooksToAudioBooks/kokoro-tts-main
```

**Features:**
- Automatically splits text into ~4000 character chunks (respects paragraphs)
- **Skip already processed books** - checks for existing audio files
- Generates numbered WAV files: `bookname_001.wav`, `bookname_002.wav`, etc.
- Progress tracking with time estimates
- Output organized in `Audiobooks/` subdirectory

**Voice Options (edit in script if needed):**
- `speed=0.8` - Narration speed (0.5-2.0)
- `voice="am_echo"` - Voice selection
- `lang="en-us"` - Language

**Output Location:**
```
kokoro-tts-main/Audiobooks/{book_name}/
    ├── {book_name}_001.wav
    ├── {book_name}_002.wav
    ├── {book_name}_003.wav
    └── ...
```

---

## Complete Example Workflow

```bash
# 1. Convert PDF to Markdown
python claudeOCR3.py "Al_Ghazali_Book.pdf"
# Output: Al_Ghazali_Book_output.md

# 2. Clean the markdown (edit filterClaudeOCR3.py first!)
# Set: input_file = "Al_Ghazali_Book_output.md"
# Set: output_file = "Al_Ghazali_Book_cleaned.md"
python filterClaudeOCR3.py

# 3. Generate audiobook
python run_koko_flexible.py "Al_Ghazali_Book_cleaned.md"
# Output: kokoro-tts-main/Audiobooks/Al_Ghazali_Book_cleaned/*.wav
```

---

## Troubleshooting

### OCR Script (claudeOCR3.py)

**Problem: Rate limit errors**
- **Solution:** Script automatically handles this with 5-minute exponential backoff
- The script will retry up to 5 times per page
- You can adjust `base_delay=300` (in seconds) in the script

**Problem: Content filtering blocks pages**
- **Solution:** Check `{filename}_content_blocked.log` for blocked pages
- These pages are logged and skipped automatically

**Problem: Process interrupted**
- **Solution:** Just run the script again - it will automatically resume from where it left off

### Filter Script (filterClaudeOCR3.py)

**Problem: Input file not found**
- **Solution:** Edit the `input_file` variable in the script to match your markdown file

**Problem: Not enough text removed**
- **Solution:** Check the output and add custom regex patterns for your specific book's formatting

### TTS Script (run_koko_flexible.py)

**Problem: Kokoro executable not found**
- **Solution:** Update `kokoro_dir` path in the script or pass it as an argument

**Problem: Audio sounds wrong**
- **Solution:** Adjust `speed`, `voice`, or `lang` parameters in the script

**Problem: Book already processed but needs re-generation**
- **Solution:** Delete the existing output folder: `kokoro-tts-main/Audiobooks/{book_name}/`

---

## File Structure

```
your-project/
├── claudeOCR3.py              # PDF → Markdown OCR
├── filterClaudeOCR3.py        # Markdown cleaner
├── run_koko_flexible.py       # Markdown → Audio TTS
├── .gitignore                 # Git ignore rules
├── README.md                  # This file
├── your_book.pdf              # Source PDF
├── your_book_output.md        # Raw OCR output
├── your_book_cleaned.md       # Cleaned for TTS
└── your_book_content_blocked.log  # Optional: blocked pages log
```

---

## Tips & Best Practices

1. **Always run OCR first** - The other scripts depend on having markdown output
2. **Review the cleaned markdown** - Sometimes manual editing improves TTS quality
3. **Test with a few pages first** - Use a small PDF to verify the pipeline works
4. **Monitor costs** - Each OCR run costs ~$2-5 per 100 pages
5. **Keep raw OCR output** - Don't delete `*_output.md` files, you can re-clean them
6. **Resume interrupted OCRs** - The script tracks completed pages automatically

---

## Cost Estimates

### OCR (Claude API)
- **100-page book:** ~$2-5
- **300-page book:** ~$6-15
- **Depends on:** Page complexity, text density, images

### TTS (Kokoro)
- **Free and local** - Runs on your machine
- **Time:** ~5-10 minutes per 50 pages of text

---

## Git Ignore Exception

To allow README.md while ignoring other .md files, add this to `.gitignore`:

```gitignore
# Ignore all markdown files
*.md

# But allow README.md
!README.md
```

---

## Support

For issues or questions:
- Claude API: https://docs.anthropic.com
- Kokoro TTS: https://github.com/thewh1teagle/kokoro
- PyPDF2: https://pypdf2.readthedocs.io

---

## License

This is a personal project for converting books to audiobooks. Ensure you have the rights to convert any books you process.

---

**Last Updated:** December 2025