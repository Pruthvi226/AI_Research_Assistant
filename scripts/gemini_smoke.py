"""Single synthetic check. Never log keys or provider bodies."""
import os
import secrets
import sys


def run():
    from gemini_engine import GeminiEngine
    engine = GeminiEngine()
    nonce = secrets.token_hex(5)
    answer = engine.generate_text('Reply only with this exact code: ' + nonce)
    return nonce in answer


if __name__ == '__main__':
    if not os.environ.get('GEMINI_API_KEY'):
        sys.exit('GEMINI_API_KEY not configured')
    try:
        ok = run()
    except Exception:
        sys.exit('Gemini generation failed. Check model, key and quota.')
    if not ok:
        sys.exit('Unexpected Gemini response')
    print('PASS live Gemini synthetic challenge')
