"""Tests for the skill. They never call the real API."""
import json
import pathlib
import string
import sys
import unittest
from unittest import mock
from xml.etree import ElementTree

from events import alexa_request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lambda"))

import lambda_function as skill  # noqa: E402

ENGLISH = skill.TEXTS["en"]


def api_reply(answer="Air scatters blue light.", suggestions=("Why are sunsets red", "What about Mars")):
    """Returns a successful reply from the API."""
    content = json.dumps({"answer": answer, "suggestions": list(suggestions)})
    return api_content(content)


def api_content(content, finish_reason="stop"):
    """Returns a successful reply from the API with this exact content."""
    reply = mock.Mock(ok=True, status_code=200, text=str(content))
    reply.json.return_value = {"choices": [{"finish_reason": finish_reason, "message": {"content": content}}]}
    return reply


def api_error(status_code):
    """Returns an error from the API."""
    return mock.Mock(ok=False, status_code=status_code, text="error details")


def load(path):
    """Reads a JSON file of the repository."""
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ConversationTest(unittest.TestCase):
    def setUp(self):
        key = mock.patch.object(skill, "api_key", "test-key")
        key.start()
        self.addCleanup(key.stop)
        post = mock.patch.object(skill.requests, "post", return_value=api_reply())
        self.post = post.start()
        self.addCleanup(post.stop)

    def send(self, *args, **kwargs):
        return skill.lambda_handler(alexa_request(*args, **kwargs), None)

    def ask(self, query="why is the sky blue", **kwargs):
        return self.send("IntentRequest", intent="GptQueryIntent", query=query, **kwargs)

    def speech(self, result):
        """Returns the spoken text. Fails if the speech markup is not valid."""
        ssml = result["response"]["outputSpeech"]["ssml"]
        return "".join(ElementTree.fromstring(ssml).itertext())

    def sent_messages(self):
        return self.post.call_args[1]["json"]["messages"]

    def test_opens_in_the_language_of_the_skill(self):
        result = self.send("LaunchRequest", locale="pt-BR")
        self.assertEqual(self.speech(result), skill.TEXTS["pt"]["welcome"])
        self.assertFalse(result["response"]["shouldEndSession"])

    def test_other_languages_fall_back_to_english(self):
        self.assertEqual(self.speech(self.send("LaunchRequest", locale="nl-NL")), ENGLISH["welcome"])

    def test_answers_with_suggestions_in_a_single_api_call(self):
        speech = self.speech(self.ask())
        self.assertTrue(speech.startswith("Air scatters blue light."))
        self.assertIn("You could ask: Why are sunsets red, or: What about Mars.", speech)
        self.assertEqual(self.post.call_count, 1)

    def test_asks_the_model_for_the_language_of_the_skill(self):
        self.ask(locale="pt-BR")
        self.assertIn("Answer in Brazilian Portuguese", self.sent_messages()[0]["content"])

    def test_remembers_the_conversation(self):
        first = self.ask("who painted the mona lisa")
        self.ask("when was he born", attributes=first["sessionAttributes"])
        contents = [message["content"] for message in self.sent_messages()[1:]]
        self.assertEqual(contents, ["who painted the mona lisa", "Air scatters blue light.", "when was he born"])

    def test_keeps_only_the_latest_questions(self):
        history = [["question %d" % number, "answer"] for number in range(skill.MAX_HISTORY)]
        result = self.ask("the latest", attributes={"chat_history": history})
        kept = result["sessionAttributes"]["chat_history"]
        self.assertEqual(len(kept), skill.MAX_HISTORY)
        self.assertEqual(kept[0][0], "question 1")
        self.assertEqual(kept[-1][0], "the latest")

    def test_special_characters_do_not_break_the_speech(self):
        self.post.return_value = api_reply("AT&T says 3 < 5 & 5 > 3.", ("What is R&D", "Is 1 < 2"))
        speech = self.speech(self.ask())
        self.assertIn("AT&T says 3 < 5 & 5 > 3.", speech)
        self.assertIn("What is R&D", speech)

    def test_accepts_plain_text_from_other_providers(self):
        self.post.return_value = api_content("Just text.")
        self.assertEqual(self.speech(self.ask()), "Just text.")

    def test_says_when_the_api_is_too_slow(self):
        self.post.side_effect = skill.requests.exceptions.Timeout()
        result = self.ask(attributes={"chat_history": [["before", "answer"]]})
        self.assertEqual(self.speech(result), ENGLISH["timeout"])
        self.assertEqual(result["sessionAttributes"]["chat_history"], [["before", "answer"]])

    def test_says_what_went_wrong_with_the_api(self):
        self.post.return_value = api_error(429)
        self.assertEqual(self.speech(self.ask()), ENGLISH["quota"])
        self.post.return_value = api_error(404)
        self.assertIn("404", self.speech(self.ask()))

    def test_incomplete_replies_are_errors(self):
        for reply in (api_content(None), api_content('{"answer": "Half an', finish_reason="length")):
            self.post.return_value = reply
            self.assertEqual(self.speech(self.ask()), ENGLISH["error"])

    def test_unexpected_errors_get_a_spoken_answer(self):
        self.post.side_effect = ValueError("unexpected")
        self.assertEqual(self.speech(self.ask()), ENGLISH["error"])

    def test_asks_for_the_key_when_it_is_missing(self):
        with mock.patch.object(skill, "api_key", "YOUR_API_KEY"):
            self.assertEqual(self.speech(self.ask()), ENGLISH["no_key"])
        self.post.assert_not_called()

    def test_ignores_spaces_around_the_key(self):
        with mock.patch.object(skill, "api_key", " test-key\n"):
            self.ask()
        self.assertEqual(self.post.call_args[1]["headers"]["Authorization"], "Bearer test-key")

    def test_can_leave_out_the_reasoning_setting(self):
        self.ask()
        self.assertEqual(self.post.call_args[1]["json"]["reasoning_effort"], "none")
        with mock.patch.object(skill, "reasoning_effort", ""):
            self.ask()
        self.assertNotIn("reasoning_effort", self.post.call_args[1]["json"])

    def test_asks_again_when_it_heard_nothing(self):
        self.assertEqual(self.speech(self.ask(query=None)), ENGLISH["reprompt"])
        self.post.assert_not_called()

    def test_clears_the_conversation(self):
        attributes = {"chat_history": [["before", "answer"]]}
        result = self.send("IntentRequest", intent="ClearContextIntent", attributes=attributes)
        self.assertEqual(self.speech(result), ENGLISH["cleared"])
        self.assertEqual(result["sessionAttributes"]["chat_history"], [])

    def test_leaves_the_skill(self):
        for intent in ("AMAZON.CancelIntent", "AMAZON.StopIntent", "AMAZON.NavigateHomeIntent"):
            result = self.send("IntentRequest", intent=intent)
            self.assertEqual(self.speech(result), ENGLISH["goodbye"])
            self.assertTrue(result["response"]["shouldEndSession"])

    def test_says_nothing_when_the_session_ends(self):
        result = self.send("SessionEndedRequest", reason="USER_INITIATED")
        self.assertNotIn("outputSpeech", result.get("response") or {})

    def test_every_intent_has_a_handler(self):
        for intent in load("json_editor.json")["interactionModel"]["languageModel"]["intents"]:
            result = self.send("IntentRequest", intent=intent["name"], query="why is the sky blue")
            self.assertNotEqual(self.speech(result), ENGLISH["error"], intent["name"])


class FilesTest(unittest.TestCase):
    def test_every_language_has_every_text(self):
        def fields(text):
            return sorted(field for _, field, _, _ in string.Formatter().parse(text) if field is not None)

        for language, texts in skill.TEXTS.items():
            self.assertEqual(set(texts), set(ENGLISH), language)
            for key, text in texts.items():
                self.assertEqual(fields(text), fields(ENGLISH[key]), (language, key))

    def test_voice_models(self):
        locales = load("skill.json")["manifest"]["publishingInformation"]["locales"]
        expected = {intent["name"] for intent in load("json_editor.json")["interactionModel"]["languageModel"]["intents"]}
        paths = sorted((ROOT / "models").glob("*.json"))
        self.assertEqual({path.stem for path in paths}, set(locales))
        for path in paths:
            language_model = load(path)["interactionModel"]["languageModel"]
            # Alexa rejects one-word invocation names.
            self.assertGreaterEqual(len(language_model["invocationName"].split()), 2, path.name)
            self.assertEqual({intent["name"] for intent in language_model["intents"]}, expected, path.name)
            self.assertIn(path.stem.split("-")[0], skill.TEXTS)


if __name__ == "__main__":
    unittest.main()
