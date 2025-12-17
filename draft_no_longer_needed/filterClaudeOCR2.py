import re
from pathlib import Path

def clean_markdown(input_path, output_path):
    """
    Clean OCR-generated markdown by removing:
    - Page markers [Page X]
    - Redundant title headers
    - Footnote definitions (but keep inline citations)
    - Extra spacing and formatting issues
    """
    
    print(f"Reading file: {input_path}")
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    original_length = len(content)
    
    # Step 1: Remove page markers
    # Matches: [Page 12], [Page 123], etc.
    content = re.sub(r'\[Page \d+\]\s*\n*', '', content)
    print("✓ Removed page markers")
    
    # Step 2: Remove redundant "THE ALCHEMY OF HAPPINESS" headers
    # Keep the first one, remove subsequent ones
    # This matches various forms: # THE ALCHEMY OF HAPPINESS, ## THE ALCHEMY, etc.
    first_occurrence = True
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Check if line is a redundant title header
        if re.match(r'^#{1,6}\s*THE ALCHEMY OF HAPPINESS\s*$', line.strip(), re.IGNORECASE):
            if first_occurrence:
                first_occurrence = False
                cleaned_lines.append(line)  # Keep first one
            else:
                continue  # Skip subsequent ones
        else:
            cleaned_lines.append(line)
    
    content = '\n'.join(cleaned_lines)
    print("✓ Removed redundant title headers")
    
    # Step 3: Remove footnote definitions
    # Matches: [^1]: Full citation text...
    # This preserves inline citations like "text[^1]" but removes the definitions
    
    # Pattern explanation:
    # \[\^\d+\]:  - matches [^1]:, [^2]:, etc.
    # .*?         - matches any content (non-greedy)
    # (?=\n\n|\n\[|\Z) - stops at double newline, next footnote, or end of string
    
    content = re.sub(
        r'\[\^(\d+)\]:\s*[^\n]*(?:\n(?!\n|\[\^)\s*[^\n]*)*',
        '',
        content,
        flags=re.MULTILINE
    )
    print("✓ Removed footnote definitions (kept inline citations)")
    
    # Step 4: Clean up excessive whitespace
    # Replace 3+ newlines with just 2 newlines
    content = re.sub(r'\n{3,}', '\n\n', content)
    print("✓ Cleaned excessive whitespace")
    
    # Step 5: Remove trailing whitespace from lines
    lines = content.split('\n')
    lines = [line.rstrip() for line in lines]
    content = '\n'.join(lines)
    print("✓ Removed trailing whitespace")
    
    # Step 6: Ensure file ends with single newline
    content = content.strip() + '\n'
    
    # Step 7: Remove any standalone horizontal rules that might be artifacts
    # Only if they appear alone on a line with excessive spacing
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
    input_file = "Imam Al-Ghazali - The Alchemy of Happiness.md"
    output_file = "out5.md"
    
    # Check if input file exists
    if not Path(input_file).exists():
        print(f"❌ Error: Input file '{input_file}' not found")
        print(f"   Make sure you've run the OCR script first!")
        exit(1)
    
    # Run the cleaning
    try:
        result = clean_markdown(input_file, output_file)
        print("\n✓ Done! Your cleaned markdown is ready to use.")
        
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        import traceback
        traceback.print_exc()