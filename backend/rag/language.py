"""
KSP Sentinel — Language Detection + Translation Layer

Detects language of incoming query and translates:
  Kannada → English  (pre-query, for retrieval)
  English → Kannada  (post-response, if original was Kannada)

Falls back to deep_translator (Google Translate) if langdetect fails.
"""

from typing import Tuple


def detect_language(text: str) -> str:
    """
    Auto-detect language of text.
    Returns ISO-639-1 code: 'en', 'kn', etc.
    """
    try:
        from langdetect import detect, DetectorFactory
        DetectorFactory.seed = 42   # reproducible
        lang = detect(text)
        return lang
    except Exception:
        # If Kannada script chars present, classify as Kannada
        if any("\u0C80" <= ch <= "\u0CFF" for ch in text):
            return "kn"
        return "en"


def translate(text: str, src: str = "kn", dest: str = "en") -> str:
    """
    Translate text between languages using deep_translator.
    Falls back to returning original text on failure.
    """
    if src == dest:
        return text
    try:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source=src, target=dest).translate(text)
        return result or text
    except Exception as e:
        print(f"⚠️  Translation failed ({src}→{dest}): {e}")
        return text


def prepare_query(query: str, language: str = "auto") -> Tuple[str, str]:
    """
    Main entry point for query preparation.

    Args:
        query:    Raw user query (may be Kannada or English)
        language: 'en' | 'kn' | 'auto' (auto = detect)

    Returns:
        (english_query, detected_language)
        english_query is ready for embedding + SQL retrieval
    """
    # Auto-detect if not specified
    if language == "auto" or not language:
        detected = detect_language(query)
    else:
        detected = language

    # If Kannada, translate to English for retrieval
    if detected == "kn":
        english_query = translate(query, src="kn", dest="en")
        return english_query, "kn"

    return query, detected


def localize_response(response: str, target_language: str) -> str:
    """
    Translate the AI response back to the user's language if needed.
    """
    if target_language == "kn":
        return translate(response, src="en", dest="kn")
    return response
