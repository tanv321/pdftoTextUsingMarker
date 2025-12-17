import base64
import json
import requests
from pathlib import Path
import sys
import tempfile
import os
import time

def pdf_to_markdown_ollama(
    pdf_path,
    output_path="output.md",
    start_page=1,
    model="llama3.2-vision",
    ollama_url="http://localhost:11434",
    dpi=300,  # Higher DPI for better quality
    stream_output=True
):
    """
    Convert PDF to markdown using Ollama with improved prompting
    """
    
    print(f"🔍 Model: {model}")
    print(f"📄 PDF: {pdf_path}")
    print(f"💾 Output: {output_path}")
    print(f"🎨 DPI: {dpi}\n")
    
    if not Path(pdf_path).exists():
        print(f"❌ PDF not found: {pdf_path}")
        return None
    
    # Import PDF processing
    try:
        from pdf2image import convert_from_path
    except ImportError:
        print("❌ Missing: pdf2image")
        print("   Install: pip install pdf2image")
        print("   Also: brew install poppler (macOS)")
        return None
    
    # Convert PDF to images
    print("🖼️  Converting PDF to images...")
    try:
        images = convert_from_path(pdf_path, dpi=dpi)
        print(f"✅ {len(images)} pages converted\n")
    except Exception as e:
        print(f"❌ Conversion error: {e}")
        return None
    
    # Open output file for real-time writing
    output_file = open(output_path, "w", encoding="utf-8")
    
    # Process each page
    pages_processed = 0
    total_chars = 0
    
    for idx, image in enumerate(images):
        page_num = start_page + idx
        print(f"{'='*60}")
        print(f"📖 PAGE {page_num} ({idx + 1}/{len(images)})")
        print(f"{'='*60}")
        
        # Save image temporarily
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image.save(tmp.name, "PNG")
            tmp_path = tmp.name
        
        try:
            with open(tmp_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")
        finally:
            os.unlink(tmp_path)
        
        # Improved prompt - more explicit instructions
        prompt = f"""You are performing OCR (Optical Character Recognition) on a scanned book page. Your job is to transcribe EVERY SINGLE WORD you see.

CRITICAL RULES:
1. Start your response with: [Page {page_num}]
2. DO NOT use "..." or ellipses to skip text
3. DO NOT summarize - transcribe word-for-word
4. Transcribe EVERYTHING including headers, body text, footnotes
5. If you see special formatting, use markdown:
   - Headings: # or ## or ###
   - Bold: **text**
   - Italic: *text*
   - Footnotes: [^1]: footnote text
6. Preserve paragraph breaks with blank lines
7. Keep all punctuation, quotes, and special characters exactly as shown
8. Include diacritical marks (ḥ, ī, ā, etc.) if present

IMPORTANT: Type out every word completely. Do not abbreviate or skip any text.

Now transcribe this page completely:"""

        # Try to process the page
        try:
            response = requests.post(
                f"{ollama_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "images": [image_data],
                    "stream": stream_output,
                    "options": {
                        "temperature": 0.1,  # More deterministic
                        "top_p": 0.9,
                        "num_predict": 4096  # Allow longer responses
                    }
                },
                stream=stream_output,
                timeout=900  # 15 minutes
            )
            
            if response.status_code != 200:
                print(f"   ❌ HTTP {response.status_code}")
                output_file.write(f"[Page {page_num}]\n\n*[Error: HTTP {response.status_code}]*\n\n")
                output_file.flush()
                continue
            
            # Handle streaming
            if stream_output:
                print("   📝 Transcribing...\n")
                page_text = ""
                ellipsis_count = 0
                
                for line in response.iter_lines():
                    if line:
                        try:
                            chunk = json.loads(line)
                            token = chunk.get("response", "")
                            
                            if token:
                                # Check for excessive ellipses (sign of failure)
                                if token.strip() == "...":
                                    ellipsis_count += 1
                                    if ellipsis_count > 5:
                                        print("\n   ⚠️  Too many ellipses - may be failing")
                                else:
                                    ellipsis_count = 0
                                
                                print(token, end="", flush=True)
                                page_text += token
                                
                            if chunk.get("done", False):
                                break
                        except json.JSONDecodeError:
                            continue
                
                print("\n")
            else:
                result = response.json()
                page_text = result.get("response", "")
                print(f"   📝 Extracted {len(page_text)} chars")
            
            # Validate extraction quality
            ellipsis_ratio = page_text.count("...") / max(len(page_text.split()), 1)
            
            if len(page_text) < 100:
                print(f"   ⚠️  Very short extraction ({len(page_text)} chars) - possible failure")
            elif ellipsis_ratio > 0.3:
                print(f"   ⚠️  High ellipsis ratio ({ellipsis_ratio:.1%}) - OCR may have struggled")
            else:
                print(f"   ✅ Good extraction ({len(page_text)} chars)")
            
            # Write to file
            output_file.write(page_text)
            output_file.write("\n\n")
            output_file.flush()
            
            pages_processed += 1
            total_chars += len(page_text)
            
        except requests.exceptions.Timeout:
            print(f"   ⏱️  Timeout - page may be too complex")
            output_file.write(f"[Page {page_num}]\n\n*[Timeout during OCR]*\n\n")
            output_file.flush()
        except Exception as e:
            print(f"   ❌ Error: {e}")
            output_file.write(f"[Page {page_num}]\n\n*[Error: {str(e)}]*\n\n")
            output_file.flush()
        
        print()
    
    output_file.close()
    
    # Final summary
    print("="*60)
    print("📊 SUMMARY")
    print("="*60)
    print(f"✅ Pages processed: {pages_processed}/{len(images)}")
    print(f"📏 Total extracted: {total_chars:,} characters")
    print(f"📂 Saved to: {output_path}")
    
    # Quality warning
    if total_chars < len(images) * 500:  # Less than ~500 chars per page
        print("\n⚠️  WARNING: Output seems unusually short.")
        print("   Suggestions:")
        print("   • Try a different model: ollama pull llava:13b")
        print("   • Increase DPI (currently {dpi})")
        print("   • Use Claude API instead (better OCR quality)")
    
    return total_chars > 0


def check_ollama():
    """Check Ollama status and models"""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get("models", [])
            vision_models = [m["name"] for m in models 
                           if "vision" in m["name"].lower() or "llava" in m["name"].lower()]
            return True, vision_models
        return True, []
    except:
        return False, []


if __name__ == "__main__":
    print("="*60)
    print("🦙 Ollama PDF OCR - Improved Version")
    print("="*60)
    print()
    
    # Check Ollama
    running, available = check_ollama()
    
    if not running:
        print("❌ Ollama not running!")
        print("\n📖 Quick start:")
        print("   ollama serve")
        sys.exit(1)
    
    print("✅ Ollama running")
    
    if available:
        print(f"📦 Available: {', '.join(available)}")
    else:
        print("⚠️  No vision models - installing...")
        import subprocess
        subprocess.run(["ollama", "pull", "llama3.2-vision"])
        available = ["llama3.2-vision"]
    
    print()
    
    # Recommend better models if available
    recommended = None
    if any("llava:13b" in m for m in available):
        recommended = next(m for m in available if "llava:13b" in m)
        print("💡 Using llava:13b (better for OCR)")
    elif any("llava:34b" in m for m in available):
        recommended = next(m for m in available if "llava:34b" in m)
        print("💡 Using llava:34b (best quality)")
    elif any("llama3.2-vision" in m for m in available):
        recommended = next(m for m in available if "llama3.2-vision" in m)
        print("💡 Using llama3.2-vision")
    else:
        recommended = available[0] if available else "llama3.2-vision"
    
    print(f"🎯 Selected model: {recommended}\n")
    
    # Optional: suggest better model
    if "llava:13b" not in str(available) and "llava:34b" not in str(available):
        print("💡 TIP: For better OCR, try: ollama pull llava:13b")
        print()
    
    # Configuration
    pdf_path = "The_Alchemy_of_Happiness-48-52.pdf"
    output_path = "output_ollama.md"
    
    # Run
    success = pdf_to_markdown_ollama(
        pdf_path=pdf_path,
        output_path=output_path,
        start_page=48,
        model=recommended,
        dpi=300,  # Higher quality
        stream_output=True
    )
    
    if success:
        print("\n🎉 Done!")
    else:
        print("\n❌ Failed - consider using Claude API for better results")
        sys.exit(1)