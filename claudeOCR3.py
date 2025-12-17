import anthropic
import base64
import os
import re
import sys
import time
from pathlib import Path
from PyPDF2 import PdfReader, PdfWriter

def extract_single_page_pdf(pdf_path, page_number, temp_dir="temp_pages"):
    """Extract a single page from PDF and save as temporary file"""
    Path(temp_dir).mkdir(exist_ok=True)
    
    reader = PdfReader(pdf_path)
    writer = PdfWriter()
    writer.add_page(reader.pages[page_number])
    
    temp_path = f"{temp_dir}/page_{page_number}.pdf"
    with open(temp_path, "wb") as f:
        writer.write(f)
    
    return temp_path

def get_processed_pages(output_path, page_marker_style="bracket"):
    """Check which pages have already been processed"""
    if not Path(output_path).exists():
        return set()
    
    try:
        with open(output_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Extract page numbers based on marker style
        if page_marker_style == "bracket":
            pattern = r'\[Page (\d+)\]'
        elif page_marker_style == "comment":
            pattern = r'<!-- Page (\d+) -->'
        elif page_marker_style == "heading":
            pattern = r'## Page (\d+)'
        else:
            pattern = r'\[Page (\d+)\]'
        
        matches = re.findall(pattern, content)
        processed = set(int(page) for page in matches)
        return processed
    except Exception as e:
        print(f"Warning: Could not read existing output file: {e}")
        return set()

def log_content_block(log_path, page_number):
    """Log pages that were blocked by content filtering"""
    with open(log_path, "a", encoding="utf-8") as f:
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        f.write(f"[{timestamp}] Content filtering prevented page {page_number} from being processed\n")

def process_single_page(
    pdf_path,
    page_number,
    actual_page_num,
    page_marker_style="bracket",
    footnote_style="standard",
    max_retries=5,
    base_delay=300  # 5 minutes in seconds
):
    """Process a single page with retry logic for rate limits and errors"""
    
    client = anthropic.Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY")
    )
    
    # Extract this page to a temporary PDF
    temp_pdf = extract_single_page_pdf(pdf_path, page_number)
    
    # Read and encode the single page PDF
    with open(temp_pdf, "rb") as f:
        pdf_data = base64.standard_b64encode(f.read()).decode("utf-8")
    
    # Clean up temp file
    os.remove(temp_pdf)
    
    # Determine page marker format
    page_marker_examples = {
        "bracket": f"[Page {actual_page_num}]",
        "comment": f"<!-- Page {actual_page_num} -->",
        "heading": f"## Page {actual_page_num}"
    }
    
    # Determine footnote format
    footnote_examples = {
        "standard": "In text: [^1] and at bottom: [^1]: Footnote text",
        "inline": "In text with inline notation: ^[Footnote text]",
        "endnotes": "Number in text [^1] and collect all footnotes at the document end"
    }
    
    prompt = f"""Please extract all text from this PDF page and convert it to clean, well-structured markdown format.

**CRITICAL REQUIREMENTS:**

1. **PAGE MARKER**:
   - Start your output with: {page_marker_examples[page_marker_style]}
   - This is page {actual_page_num} of the document

2. **FOOTNOTES & CITATIONS**:
   - Use this format: {footnote_examples[footnote_style]}
   - Preserve the exact citation format (e.g., "Koran, 50:22", "Hadith narrated by...")
   - Keep footnote numbering as it appears on the page
   - Maintain all diacritical marks in transliterations (ḥadīth, nabī, etc.)

3. **STRUCTURE & FORMATTING**:
   - Preserve all headings (use # for chapter, ## for sections, ### for subsections)
   - Keep paragraph breaks
   - Maintain section dividers (use --- for horizontal rules)
   - Preserve emphasis: **bold** and *italic*
   - Keep block quotes with > prefix

4. **ACCURACY**:
   - Capture every word, including:
     * Arabic/Persian transliterations with all diacritics
     * Special characters and symbols
     * Quote marks (", ', ", ")
     * Em dashes (—), en dashes (–), hyphens (-)
   - Preserve original spelling and punctuation exactly

5. **SPECIAL ELEMENTS**:
   - Label introductions, prefaces, or preambles clearly
   - Mark poetry or verse sections distinctly
   - Identify quoted passages
   - Note any marginalia or side notes

Please be meticulous and comprehensive."""

    # Retry logic with exponential backoff
    for attempt in range(max_retries):
        try:
            message = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "document",
                                "source": {
                                    "type": "base64",
                                    "media_type": "application/pdf",
                                    "data": pdf_data,
                                },
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ],
                    }
                ],
            )
            
            markdown_text = message.content[0].text
            return markdown_text, message.usage.input_tokens, message.usage.output_tokens
            
        except anthropic.BadRequestError as e:
            # Check if this is a content filtering block
            error_str = str(e)
            if "content filtering policy" in error_str.lower():
                # Content filtering - don't retry, just raise with special marker
                raise ContentFilteringError(f"Page {actual_page_num} blocked by content filtering")
            else:
                # Other bad request error - retry with backoff
                if attempt < max_retries - 1:
                    wait_time = base_delay * (2 ** attempt)  # 5min, 10min, 20min, 40min, 80min
                    print(f"\n   ⚠ Bad request error. Waiting {wait_time//60}min before retry {attempt + 1}/{max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Bad request error after {max_retries} attempts: {e}")
            
        except anthropic.RateLimitError as e:
            if attempt < max_retries - 1:
                wait_time = base_delay * (2 ** attempt)  # 5min, 10min, 20min, 40min, 80min
                print(f"\n   ⚠ Rate limit hit. Waiting {wait_time//60}min before retry {attempt + 1}/{max_retries}...")
                time.sleep(wait_time)
            else:
                raise Exception(f"Rate limit exceeded after {max_retries} attempts: {e}")
                
        except anthropic.APIError as e:
            if attempt < max_retries - 1:
                wait_time = base_delay * (2 ** attempt)  # 5min, 10min, 20min, 40min, 80min
                print(f"\n   ⚠ API error. Waiting {wait_time//60}min before retry {attempt + 1}/{max_retries}...")
                time.sleep(wait_time)
            else:
                raise Exception(f"API error after {max_retries} attempts: {e}")
                
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = base_delay
                print(f"\n   ⚠ Error: {e}. Retrying in {wait_time//60}min...")
                time.sleep(wait_time)
            else:
                raise Exception(f"Failed after {max_retries} attempts: {e}")


class ContentFilteringError(Exception):
    """Custom exception for content filtering blocks"""
    pass


def pdf_to_markdown(
    pdf_path, 
    output_path=None,
    start_page=1,
    end_page=None,
    page_marker_style="bracket",
    footnote_style="standard",
    delay_between_pages=1.0,
):
    """
    Convert PDF to markdown, processing one page at a time with real-time writing
    
    Args:
        pdf_path: Path to the PDF file
        output_path: Where to save the markdown output (None = auto-generate)
        start_page: Starting page number for labeling (e.g., if PDF starts at page 12)
        end_page: Ending page number for labeling (None = process all pages)
        page_marker_style: "bracket", "comment", or "heading"
        footnote_style: "standard", "inline", or "endnotes"
        delay_between_pages: Delay in seconds between API calls to avoid rate limits
    """
    
    # Auto-generate output path if not provided
    if output_path is None:
        pdf_name = Path(pdf_path).stem
        output_path = f"{pdf_name}_output.md"
    
    # Generate log path for content filtering blocks
    output_stem = Path(output_path).stem
    log_path = f"{output_stem}_content_blocked.log"
    
    print(f"Reading PDF: {pdf_path}")
    
    # Get total pages
    reader = PdfReader(pdf_path)
    total_pages = len(reader.pages)
    
    if end_page is None:
        end_page = start_page + total_pages - 1
    
    pages_to_process = min(total_pages, end_page - start_page + 1)
    
    # Check which pages are already processed
    processed_pages = get_processed_pages(output_path, page_marker_style)
    if processed_pages:
        print(f"Found {len(processed_pages)} already processed pages, will skip them")
    
    print(f"PDF has {total_pages} pages")
    print(f"Processing pages {start_page} to {end_page} ({pages_to_process} pages)")
    print(f"Output will be written to: {output_path}")
    print(f"Content filtering log: {log_path}")
    print(f"Starting conversion (one page at a time)...\n")
    
    # Open output file in append mode for real-time writing
    total_input_tokens = 0
    total_output_tokens = 0
    skipped_count = 0
    blocked_count = 0
    
    # Create output file if it doesn't exist
    if not Path(output_path).exists():
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("")  # Create empty file
    
    # Process each page
    for i in range(pages_to_process):
        actual_page_num = start_page + i
        
        # Skip if already processed
        if actual_page_num in processed_pages:
            print(f"[{i+1}/{pages_to_process}] Page {actual_page_num} already processed - Skipping")
            skipped_count += 1
            continue
        
        print(f"[{i+1}/{pages_to_process}] Processing page {actual_page_num}... ", end="", flush=True)
        
        try:
            # Process the page (with retries built in)
            markdown, input_tokens, output_tokens = process_single_page(
                pdf_path=pdf_path,
                page_number=i,
                actual_page_num=actual_page_num,
                page_marker_style=page_marker_style,
                footnote_style=footnote_style
            )
            
            # Write immediately to file
            with open(output_path, "a", encoding="utf-8") as f:
                if Path(output_path).stat().st_size > 0:  # If file has content
                    f.write("\n\n")  # Add spacing between pages
                f.write(markdown)
            
            total_input_tokens += input_tokens
            total_output_tokens += output_tokens
            
            print(f"✓ ({output_tokens} tokens) - Written to file")
            
            # Delay between pages to avoid rate limits
            if i < pages_to_process - 1:  # Don't delay after last page
                time.sleep(delay_between_pages)
        
        except ContentFilteringError as e:
            # Log the blocked page
            log_content_block(log_path, actual_page_num)
            blocked_count += 1
            print(f"⚠ BLOCKED by content filtering - Logged to {log_path}")
            continue
        
        except Exception as e:
            print(f"\n❌ Error on page {actual_page_num}: {e}")
            raise
    
    # Post-process for endnotes if needed
    if footnote_style == "endnotes":
        print("\nPost-processing: Collecting endnotes...")
        with open(output_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        content = collect_endnotes(content)
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
    
    # Print statistics
    with open(output_path, "r", encoding="utf-8") as f:
        final_content = f.read()
    
    footnotes = len(re.findall(r'\[\^\d+\]:', final_content))
    
    print(f"\n{'='*60}")
    print(f"✓ SUCCESS! PDF converted to {output_path}")
    print(f"✓ Output length: {len(final_content):,} characters")
    print(f"✓ Pages processed: {pages_to_process - skipped_count - blocked_count}")
    print(f"✓ Pages skipped (already done): {skipped_count}")
    print(f"✓ Pages blocked (content filtering): {blocked_count}")
    print(f"✓ Footnotes found: {footnotes}")
    print(f"✓ Total tokens: ~{total_input_tokens:,} input, ~{total_output_tokens:,} output")
    print(f"✓ Estimated cost: ${(total_input_tokens * 0.003 + total_output_tokens * 0.015) / 1000:.2f}")
    if blocked_count > 0:
        print(f"⚠ Check {log_path} for blocked pages")
    print(f"{'='*60}")
    
    return final_content


def collect_endnotes(text):
    """Collect all footnotes and move them to the end"""
    footnotes = []
    footnote_pattern = r'\[\^(\d+)\]: (.+?)(?=\n\[|\n\n|$)'
    
    # Extract all footnotes
    for match in re.finditer(footnote_pattern, text, re.DOTALL):
        footnotes.append(match.group(0))
    
    # Remove footnotes from text
    text = re.sub(footnote_pattern, '', text, flags=re.DOTALL)
    
    # Add all footnotes at the end
    if footnotes:
        text += "\n\n---\n\n# Endnotes\n\n" + "\n\n".join(footnotes)
    
    return text


if __name__ == "__main__":
    # Check for API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("❌ Error: Please set ANTHROPIC_API_KEY environment variable")
        print("   Example: export ANTHROPIC_API_KEY='your-key-here'")
        sys.exit(1)
    
    # Parse command line arguments
    if len(sys.argv) < 2:
        print("Usage: python script.py <pdf_path> [output_path]")
        print("\nExamples:")
        print("  python script.py book.pdf")
        print("  python script.py /path/to/book.pdf")
        print("  python script.py book.pdf custom_output.md")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Check if PDF exists
    if not Path(pdf_path).exists():
        print(f"❌ Error: PDF file '{pdf_path}' not found")
        sys.exit(1)
    
    # Run the conversion
    try:
        result = pdf_to_markdown(
            pdf_path=pdf_path,
            output_path=output_path,
            start_page=1,
            end_page=None,  # Process all pages
            page_marker_style="bracket",
            footnote_style="standard",
            delay_between_pages=1.0
        )
        
        print("\n✓ Done! Check the output file for results.")
        
    except KeyboardInterrupt:
        print("\n\n⚠ Process interrupted by user. Progress has been saved.")
        print("   Run the script again to resume from where you left off.")
        sys.exit(0)
        
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)