import re

def clean_text(raw_text: str) -> str:
    """
    Clean and normalize extracted text to ensure high quality input for the LLM.
    Removes NULL bytes, multiple whitespaces, and normalizes line endings.
    """
    if not raw_text:
        return ""
        
    # Remove NULL bytes (can cause issues with some databases or APIs)
    text = raw_text.replace('\x00', '')
    
    # Replace non-breaking spaces with normal spaces
    text = text.replace('\xa0', ' ')
    
    # Normalize line endings to standard \n
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # Remove multiple consecutive blank lines (reduce to max 2)
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Remove multiple consecutive spaces (reduce to 1)
    text = re.sub(r' +', ' ', text)
    
    # Strip leading and trailing whitespace from each line and from the overall text
    lines = [line.strip() for line in text.split('\n')]
    text = '\n'.join(lines)
    
    return text.strip()
