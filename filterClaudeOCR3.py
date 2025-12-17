import re
import unicodedata
from pathlib import Path

def clean_markdown(input_path, output_path):
    """
    Clean OCR-generated markdown for text-to-speech by removing:
    - Page markers [Page X]
    - Redundant title headers
    - Footnote definitions (but keep inline citations)
    - Tables (markdown tables with | separators)
    - Bold/italic asterisks (keep the text content)
    - Figure references and captions
    - Extra spacing and formatting issues
    - Unicode special characters (normalize to ASCII)
    - Reference markers like (C.2), (XII:40), etc.
    - Bracketed transliterations (keep word, remove brackets)
    """
    
    print(f"Reading file: {input_path}")
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    original_length = len(content)
    
    # Step 1: Remove page markers
    # Matches: [Page 12], [Page 123], etc.
    content = re.sub(r'\[Page \d+\]\s*\n*', '', content)
    print("✓ Removed page markers")
    
    # Step 2: Remove markdown tables
    # Matches tables with | separators, including header separators like |---|---|
    lines = content.split('\n')
    cleaned_lines = []
    in_table = False
    
    for i, line in enumerate(lines):
        # Check if this line is part of a table
        if '|' in line and line.strip().startswith('|'):
            in_table = True
            continue
        elif in_table:
            # Check if we're still in table (separator line or continuation)
            if re.match(r'^\s*\|[\s\-:|]+\|\s*$', line) or (line.strip().startswith('|') and '|' in line):
                continue
            else:
                in_table = False
                cleaned_lines.append(line)
        else:
            cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    print("✓ Removed markdown tables")
    
    # Step 3: Remove figure references and captions
    # Matches lines like: **FIGURE 2.** Richard Goldstone. © UN Photo...
    # Or: ![Figure 2. Description](image)
    # Remove the entire line if it contains FIGURE
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Skip lines with image markdown
        if re.match(r'^\s*!\[.*?\]\(.*?\)\s*$', line):
            continue
        # Skip lines with FIGURE captions (bold or not)
        if re.search(r'\*\*FIGURE\s+\d+\.?\*\*', line, re.IGNORECASE):
            continue
        # Skip lines that are just figure descriptions starting with FIGURE
        if re.match(r'^\s*FIGURE\s+\d+\.', line, re.IGNORECASE):
            continue
        cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    print("✓ Removed figure references and captions")
    
    # Step 4: Remove bold/italic asterisks formatting
    # Remove ** and * while keeping the text content
    # Handle **text** (bold)
    content = re.sub(r'\*\*([^\*]+?)\*\*', r'\1', content)
    # Handle *text* (italic)
    content = re.sub(r'\*([^\*]+?)\*', r'\1', content)
    print("✓ Removed asterisk formatting (kept text content)")
    
    # Step 5: Remove redundant title headers
    # Keep the first one, remove subsequent ones
    first_occurrence = True
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Check if line is a redundant title header (adjust pattern for your book)
        if re.match(r'^#{1,6}\s*THE ALCHEMY OF HAPPINESS\s*$', line.strip(), re.IGNORECASE):
            if first_occurrence:
                first_occurrence = False
                cleaned_lines.append(line)
            else:
                continue
        else:
            cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    print("✓ Removed redundant title headers")
    
    # Step 6: Remove footnote definitions
    # Matches: [^1]: Full citation text...
    # This preserves inline citations like "text[^1]" but removes the definitions
    content = re.sub(
        r'\[\^(\d+)\]:\s*[^\n]*(?:\n(?!\n|\[\^)\s*[^\n]*)*',
        '',
        content,
        flags=re.MULTILINE
    )
    print("✓ Removed footnote definitions (kept inline citations)")
    
    # ===== NEW TTS-SPECIFIC CLEANING STEPS =====
    
    # Step 6.5: Convert markdown headers to plain text
    # Remove # symbols but keep the heading text
    # This prevents TTS from saying "hash" or "hashtag"
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Check if line is a markdown header (starts with #)
        if re.match(r'^#{1,6}\s+', line):
            # Remove the # symbols and extra spaces, keep the text
            cleaned_line = re.sub(r'^#{1,6}\s+', '', line)
            cleaned_lines.append(cleaned_line)
        else:
            cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    print("✓ Converted markdown headers to plain text (removed # symbols)")
    
    # Step 7: Remove reference markers like (C.2), (A.1), etc.
    content = re.sub(r'\([A-Z]\.\d+\)', '', content)
    print("✓ Removed letter-number references (C.2, A.1, etc.)")
    
    # Step 8: Remove numbered references like (2), (3), etc.
    content = re.sub(r'\(\d+\)', '', content)
    print("✓ Removed numbered references (2), (3), etc.")
    
    # Step 9: Remove biblical/book references like (XII:40), (II:255)
    content = re.sub(r'\([IVXLCDM]+:\d+\)', '', content)
    print("✓ Removed Roman numeral references (XII:40, etc.)")
    
    # Step 10: Handle bracketed transliterations - keep word, remove brackets
    # This converts [ṣārim] to ṣārim (then next step will normalize it)
    content = re.sub(r'\[([^\]]+)\]', r'\1', content)
    print("✓ Removed brackets from transliterations (kept words)")
    
    # Step 11: Normalize Unicode characters to ASCII
    # This converts special chars like ṣārim to sarim
    content = unicodedata.normalize('NFKD', content)
    content = content.encode('ascii', 'ignore').decode('ascii')
    print("✓ Normalized Unicode characters to ASCII")
    
    # Step 12: Clean up any remaining problematic characters
    # Keep only standard printable ASCII, newlines, and basic punctuation
    content = re.sub(r'[^\x20-\x7E\n\r\t]', '', content)
    print("✓ Removed any remaining non-ASCII characters")
    
    # ===== END NEW STEPS =====
    
    # Step 13: Clean up excessive whitespace
    # Replace 3+ newlines with just 2 newlines
    content = re.sub(r'\n{3,}', '\n\n', content)
    print("✓ Cleaned excessive whitespace")
    
    # Step 14: Clean up any double spaces created by removals
    content = re.sub(r' {2,}', ' ', content)
    print("✓ Removed double spaces")
    
    # Step 15: Clean up spacing around punctuation
    content = re.sub(r'\s+([.,;:!?])', r'\1', content)
    print("✓ Fixed spacing around punctuation")
    
    # Step 16: Remove trailing whitespace from lines
    lines = content.split('\n')
    lines = [line.rstrip() for line in lines]
    content = '\n'.join(lines)
    print("✓ Removed trailing whitespace")
    
    # Step 17: Ensure file ends with single newline
    content = content.strip() + '\n'
    
    # Step 18: Remove any standalone horizontal rules that might be artifacts
    content = re.sub(r'\n\s*[-*_]{3,}\s*\n\s*\n', '\n\n', content)
    
    # Save cleaned content
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    
    # Calculate statistics
    final_length = len(content)
    reduction = original_length - final_length
    reduction_pct = (reduction / original_length * 100) if original_length > 0 else 0
    
    # Count remaining inline citations
    inline_citations = len(re.findall(r'\[\^\d+\](?!:)', content))
    
    print(f"\n{'='*60}")
    print(f"✓ Cleaning complete!")
    print(f"✓ Original size: {original_length:,} characters")
    print(f"✓ Final size: {final_length:,} characters")
    print(f"✓ Reduced by: {reduction:,} characters ({reduction_pct:.1f}%)")
    print(f"✓ Inline citations preserved: {inline_citations}")
    print(f"✓ Output saved to: {output_path}")
    print(f"{'='*60}")
    
    return content


if __name__ == "__main__":
    # Configuration
    input_file = "Al_Ghazali_on_the_Ninety_nine_Beautiful Names_of_God_output.md"  # Change to your input file
    output_file = "Al_Ghazali_on_the_Ninety_nine_Beautiful Names_of_God_output_output_cleaned_filtered3.3.md"
    
    # Check if input file exists
    if not Path(input_file).exists():
        print(f"❌ Error: Input file '{input_file}' not found")
        print(f"   Please update the input_file variable with your markdown file name")
        exit(1)
    
    # Run the cleaning
    try:
        result = clean_markdown(input_file, output_file)
        print("\n✓ Done! Your cleaned markdown is ready for text-to-speech.")
        
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        import traceback
        traceback.print_exc()