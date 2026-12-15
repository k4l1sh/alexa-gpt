"""Asks the skill a question through the real API, without an Echo.

Usage: OPENAI_API_KEY=your-key python tests/try_skill.py "why is the sky blue?" en-US
"""
import html
import pathlib
import re
import sys
import time

from events import alexa_request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lambda"))

from lambda_function import lambda_handler  # noqa: E402

question = sys.argv[1] if len(sys.argv) > 1 else "why is the sky blue?"
locale = sys.argv[2] if len(sys.argv) > 2 else "en-US"

start = time.time()
result = lambda_handler(alexa_request("IntentRequest", locale, "GptQueryIntent", question), None)
seconds = time.time() - start

speech = result["response"]["outputSpeech"]["ssml"]
print(html.unescape(re.sub(r"<[^>]+>", "", speech)))
print("\n%.1f seconds. Alexa waits about 8." % seconds)
