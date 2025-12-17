import os
import subprocess
import re
import shutil
from pathlib import Path
import time
import sys

def split_text_into_chunks(text, max_chars=4000):
    """Split text into chunks, respecting paragraph and sentence boundaries."""
    if isinstance(text, str):
        # Text is already loaded
        pass
    else:
        # Text is a file path
        with open(text, 'r', encoding='utf-8') as f:
            text = f.read()
    
    # Split by paragraphs first
    paragraphs = re.split(r'\n\s*\n', text)
    
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        # If adding this paragraph would exceed max_chars and we already have content,
        # start a new chunk
        if len(current_chunk) + len(paragraph) > max_chars and current_chunk:
            chunks.append(current_chunk.strip())
            current_chunk = paragraph + "\n\n"
        else:
            current_chunk += paragraph + "\n\n"
    
    # Add the last chunk if it has content
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return chunks

def sanitize_filename(filename):
    """Clean filename for safe directory/file creation."""
    # Remove file extension and clean the name
    name = Path(filename).stem
    # Replace problematic characters with underscores
    name = re.sub(r'[^\w\-_\.]', '_', name)
    # Replace multiple underscores with single ones
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing underscores
    name = name.strip('_')
    return name

def process_markdown_file(md_file_path, kokoro_dir, speed=0.8, lang="en-us", voice="am_echo"):
    """Process a single markdown file."""
    md_path = Path(md_file_path).resolve()
    kokoro_path = Path(kokoro_dir).resolve()
    
    if not md_path.exists():
        print(f"❌ Markdown file not found: {md_path}")
        return False
    
    if not kokoro_path.exists():
        print(f"❌ Kokoro TTS directory not found: {kokoro_path}")
        return False
    
    if not (kokoro_path / "kokoro-tts").exists():
        print(f"❌ Kokoro TTS executable not found in: {kokoro_path}")
        return False
    
    print(f"\n{'='*60}")
    print(f"📖 Processing: {md_path.name}")
    print(f"{'='*60}")
    
    # Read the markdown file
    print("Reading markdown file...")
    try:
        with open(md_path, 'r', encoding='utf-8') as f:
            text_content = f.read()
        print(f"✅ Read {len(text_content):,} characters from markdown file.")
    except Exception as e:
        print(f"❌ Failed to read {md_path.name}: {e}")
        return False
    
    # Create book output directory
    book_name = sanitize_filename(md_path.name)
    audiobooks_dir = kokoro_path / "Audiobooks"
    audiobooks_dir.mkdir(exist_ok=True)
    book_output_dir = audiobooks_dir / book_name
    
    # Check if book is already processed
    if book_output_dir.exists():
        existing_wavs = list(book_output_dir.glob("*.wav"))
        if existing_wavs:
            print(f"📁 Book already processed ({len(existing_wavs)} files found) - SKIPPING")
            return True
    
    # Create directories
    book_output_dir.mkdir(parents=True, exist_ok=True)
    
    # Create temporary directory for chunk files
    temp_dir = kokoro_path / "temp_chunks"
    temp_dir.mkdir(exist_ok=True)
    
    print(f"📁 Output directory: {book_output_dir}")
    
    # Split the text into chunks
    chunks = split_text_into_chunks(text_content)
    print(f"📄 Split into {len(chunks)} chunks")
    
    # Change to kokoro directory to run the executable
    original_cwd = os.getcwd()
    os.chdir(kokoro_path)
    
    start_time = time.time()
    
    try:
        for i, chunk in enumerate(chunks, 1):
            # Create temp chunk file
            chunk_file = temp_dir / f"chunk_{i}.txt"
            with open(chunk_file, 'w', encoding='utf-8') as f:
                f.write(chunk)
            
            # Create output filename
            output_file = book_output_dir / f"{book_name}_{i:03d}.wav"
            
            # Run kokoro-tts command
            cmd = [
                "./kokoro-tts",
                str(chunk_file),
                str(output_file),
                "--speed", str(speed),
                "--lang", lang,
                "--voice", voice
            ]
            
            print(f"🎤 Processing chunk {i}/{len(chunks)}: {output_file.name}")
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                print(f"✅ Successfully processed chunk {i}")
            except subprocess.CalledProcessError as e:
                print(f"❌ Error processing chunk {i}")
                print(f"Command: {' '.join(cmd)}")
                print(f"Return code: {e.returncode}")
                print(f"STDOUT: {e.stdout}")
                print(f"STDERR: {e.stderr}")
                return False
        
        elapsed_time = time.time() - start_time
        print(f"\n🎉 Book completed in {elapsed_time/60:.1f} minutes!")
        
        # Show summary
        wav_files = list(book_output_dir.glob("*.wav"))
        total_size = sum(f.stat().st_size for f in wav_files) / (1024*1024)  # MB
        print(f"📊 Generated {len(wav_files)} audio files ({total_size:.1f} MB)")
        
        return True
        
    except KeyboardInterrupt:
        print(f"\n⏹️ Processing interrupted by user")
        return False
    finally:
        # Return to original directory
        os.chdir(original_cwd)
        
        # Clean up temporary files
        if temp_dir.exists():
            shutil.rmtree(temp_dir)

def main():
    """Main function."""
    if len(sys.argv) < 2:
        print("Usage: python run_koko_flexible.py <markdown_file_path> [kokoro_dir]")
        print("\nExample:")
        print("  python run_koko_flexible.py ./Al_Ghazali_output.md")
        print("  python run_koko_flexible.py ./Al_Ghazali_output.md /path/to/kokoro-tts-main")
        sys.exit(1)
    
    md_file = sys.argv[1]
    
    # Default kokoro directory
    if len(sys.argv) >= 3:
        kokoro_dir = sys.argv[2]
    else:
        kokoro_dir = "/Users/tanval/Desktop/Programming projects/translatingBooksToAudioBooks/kokoro-tts-main"
    
    # Optional parameters
    speed = 0.8
    lang = "en-us"
    voice = "am_echo"
    
    print("=== Kokoro TTS Markdown to Audiobook ===\n")
    print(f"📖 Input file: {md_file}")
    print(f"🔧 Kokoro directory: {kokoro_dir}")
    print(f"⚡ Speed: {speed}")
    print(f"🗣️ Voice: {voice}")
    print(f"🌍 Language: {lang}\n")
    
    try:
        success = process_markdown_file(md_file, kokoro_dir, speed, lang, voice)
        if success:
            print("\n✅ Processing completed successfully!")
        else:
            print("\n❌ Processing failed!")
            sys.exit(1)
    except KeyboardInterrupt:
        print(f"\n\n⏹️ Processing stopped by user. Goodbye!")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()