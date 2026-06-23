import re
import unicodedata
from pyvi import ViTokenizer

def clean_text(text: str) -> str:
    """
    Cleans raw review text from Shopee:
    - Normalizes Unicode to NFC.
    - Removes HTML tags and URLs.
    - Standardizes Shopee-specific attributes (e.g. 'Màu sắc:Đỏ' -> 'Màu sắc: Đỏ').
    - Converts newlines to '. ' for natural sentence structure.
    - Strips emojis and special symbols, retaining only letters, digits, and basic punctuation.
    - Word segments the text using pyvi.ViTokenizer.
    """
    if not text:
        return ""
    
    # Unicode NFC normalization
    text = unicodedata.normalize("NFC", text)
    
    # Lowercase text to maintain uniformity
    text = text.lower()
    
    # Strip HTML tags
    text = re.sub(r'<[^>]*>', '', text)
    
    # Strip URLs
    text = re.sub(r'https?://\S+|www\.\S+', '', text)
    
    # Clean Shopee structural attributes like "màu sắc:đỏ\nchất liệu:thun"
    # Ensure there is a space after colons
    text = re.sub(r'(\w+):(\S)', r'\1: \2', text)
    
    # Replace newlines with period and space for natural sentence endings
    text = re.sub(r'\n+', '. ', text)
    
    # Keep standard Vietnamese alphabet, numbers, spaces, and basic punctuation
    # Strip emojis and strange control symbols
    text = re.sub(r'[^\w\s,.:;!?\-\/()\'\"]', '', text)
    
    # Collapse multiple consecutive whitespaces
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    
    # Perform word segmentation for PhoBERT input
    try:
        text = ViTokenizer.tokenize(text)
    except Exception as e:
        print(f"ViTokenizer segmentation failed: {e}")
        
    return text
