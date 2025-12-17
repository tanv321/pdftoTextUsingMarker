import anthropic
import base64
import os
import re
from pathlib import Path

def pdf_to_markdown(
    pdf_path, 
    output_path="output.md",
    start_page=1,
    page_marker_style="bracket",  # Options: "bracket", "comment", "heading"
    footnote_style="standard",    # Options: "standard", "inline", "endnotes"
):
    """
    Convert PDF to markdown with enhanced labeling
    
    Args:
        pdf_path: Path to the PDF file
        output_path: Where to save the markdown output
        start_page: Starting page number (useful if extracting middle pages)
        page_marker_style: How to mark pages
            - "bracket": [Page X]
            - "comment": <!-- Page X -->
            - "heading": ## Page X
        footnote_style: How to format footnotes
            - "standard": [^1]: Content
            - "inline": ^[Content]
            - "endnotes": Collect all at end
    """
    
    client = anthropic.Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY")
    )
    
    # Read and encode the PDF
    print(f"Reading PDF: {pdf_path}")
    with open(pdf_path, "rb") as f:
        pdf_data = base64.standard_b64encode(f.read()).decode("utf-8")
    
    # Determine page marker format
    page_marker_examples = {
        "bracket": "[Page X]",
        "comment": "<!-- Page X -->",
        "heading": "## Page X"
    }
    
    # Determine footnote format
    footnote_examples = {
        "standard": "In text: [^1] and at bottom: [^1]: Footnote text",
        "inline": "In text with inline notation: ^[Footnote text]",
        "endnotes": "Number in text [^1] and collect all footnotes at the document end"
    }
    
    prompt = f"""Please extract all text from this PDF and convert it to clean, well-structured markdown format.

**CRITICAL REQUIREMENTS:**

1. **PAGE NUMBERING**:
   - Mark the start of each page using: {page_marker_examples[page_marker_style]}
   - Start numbering from page {start_page}
   - Place the page marker at the very beginning of the page content
   - Example: If content starts on page {start_page}, use {page_marker_examples[page_marker_style].replace('X', str(start_page))}

2. **FOOTNOTES & CITATIONS**:
   - Use this format: {footnote_examples[footnote_style]}
   - Preserve the exact citation format (e.g., "Koran, 50:22", "Hadith narrated by...")
   - Keep footnote numbering sequential within each page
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

Please be meticulous and comprehensive. Quality over speed."""

    print("Sending to Claude API for OCR processing...")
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
    
    # Extract the text response
    markdown_text = message.content[0].text
    
    # Post-process if needed
    if footnote_style == "endnotes":
        markdown_text = collect_endnotes(markdown_text)
    
    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown_text)
    
    # Print statistics
    pages = len(re.findall(r'\[Page \d+\]|<!-- Page \d+ -->|^## Page \d+', markdown_text, re.MULTILINE))
    footnotes = len(re.findall(r'\[\^\d+\]:', markdown_text))
    
    print(f"\n✓ SUCCESS! PDF converted to {output_path}")
    print(f"✓ Output length: {len(markdown_text):,} characters")
    print(f"✓ Pages detected: {pages}")
    print(f"✓ Footnotes found: {footnotes}")
    print(f"✓ Tokens used: ~{message.usage.input_tokens} input, ~{message.usage.output_tokens} output")
    
    return markdown_text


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
        exit(1)
    
    # Configuration
    pdf_path = "The_Alchemy_of_Happiness-12-92.pdf"
    output_path = "output_enhanced12-92.md"
    
    # Check if PDF exists
    if not Path(pdf_path).exists():
        print(f"❌ Error: PDF file '{pdf_path}' not found")
        exit(1)
    
    # Run the conversion
    try:
        result = pdf_to_markdown(
            pdf_path=pdf_path,
            output_path=output_path,
            start_page=48,  # Since your file is pages 48-52
            page_marker_style="bracket",  # Change to "comment" or "heading" if preferred
            footnote_style="standard"     # Change to "inline" or "endnotes" if preferred
        )
        
        print("\n✓ Done! Check the output file for results.")
        
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        import traceback
        traceback.print_exc()