"""Alexa skill that answers spoken questions with ChatGPT."""
import json
import logging
import os
from xml.sax.saxutils import escape

import ask_sdk_core.utils as ask_utils
import requests
from ask_sdk_core.dispatch_components import AbstractExceptionHandler
from ask_sdk_core.dispatch_components import AbstractRequestHandler
from ask_sdk_core.skill_builder import SkillBuilder

# Set your OpenAI API key. Never share this file with your real key in it.
api_key = os.environ.get("OPENAI_API_KEY", "YOUR_API_KEY")

# The model that answers. See https://developers.openai.com/api/docs/models
model = os.environ.get("OPENAI_MODEL", "gpt-6-luna")

# How much the model thinks before it answers. "none" is the fastest, and Alexa
# only waits about 8 seconds. Use "" for a model that doesn't have this setting.
reasoning_effort = os.environ.get("OPENAI_REASONING_EFFORT", "none")

# Any API that is compatible with OpenAI's Chat Completions can go here.
api_url = os.environ.get("OPENAI_API_URL", "https://api.openai.com/v1/chat/completions")

# Change this text to give the assistant another personality.
prompt = (
    "You are a helpful voice assistant. Answer in {language}, in 50 words or less. "
    "Your answer is read aloud, so use plain sentences without markdown, lists, links or emojis. "
    "Also suggest two very short questions, up to 5 words each, that the user could ask next."
)

# Seconds to wait for the API to connect and to answer.
TIMEOUT = (1.5, 5)

# How many past questions the model can see.
MAX_HISTORY = 10

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "spoken_answer",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
                "suggestions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["answer", "suggestions"],
            "additionalProperties": False,
        },
    },
}

# What the skill says, by language. Every language needs the same entries.
TEXTS = {
    "en": {
        "language": "English",
        "welcome": "Chat G.P.T. mode activated. What would you like to know?",
        "reprompt": "You can ask another question, or say stop to finish.",
        "suggestions": "You could ask: {0}, or: {1}.",
        "help": (
            "Ask me anything, for example: why is the sky blue? "
            "To start fresh, say: clear the conversation. To finish, say: stop."
        ),
        "cleared": "I've cleared our conversation. What would you like to talk about?",
        "goodbye": "Leaving Chat G.P.T. mode.",
        "error": "Sorry, I had trouble doing what you asked. Please try again.",
        "timeout": "That answer took too long. Please try again, or ask something shorter.",
        "no_key": "The API key is missing. Add it to the skill code and deploy again.",
        "quota": (
            "The API refused the request because of a usage limit. "
            "Check the credit and the limits of your API account."
        ),
        "api_error": "The API returned error {code}. Check the skill logs for details.",
    },
    "pt": {
        "language": "Brazilian Portuguese",
        "welcome": "Modo Chat G.P.T. ativado. O que você quer saber?",
        "reprompt": "Você pode fazer outra pergunta, ou dizer parar para sair.",
        "suggestions": "Você pode perguntar: {0}, ou: {1}.",
        "help": (
            "Pergunte o que quiser, por exemplo: por que o céu é azul? "
            "Para começar do zero, diga: limpar a conversa. Para sair, diga: parar."
        ),
        "cleared": "Limpei a nossa conversa. Sobre o que você quer falar?",
        "goodbye": "Saindo do modo Chat G.P.T.",
        "error": "Desculpe, não consegui fazer isso. Tente de novo.",
        "timeout": "A resposta demorou demais. Tente de novo, ou faça uma pergunta mais curta.",
        "no_key": "Falta a chave da API. Adicione a chave no código da skill e faça o deploy de novo.",
        "quota": (
            "A API recusou o pedido por causa de um limite de uso. "
            "Confira o crédito e os limites da sua conta da API."
        ),
        "api_error": "A API retornou o erro {code}. Veja os detalhes nos logs da skill.",
    },
    "es": {
        "language": "Spanish",
        "welcome": "Modo Chat G.P.T. activado. ¿Qué quieres saber?",
        "reprompt": "Puedes hacer otra pregunta, o decir detente para terminar.",
        "suggestions": "Puedes preguntar: {0}, o: {1}.",
        "help": (
            "Pregúntame lo que quieras, por ejemplo: ¿por qué el cielo es azul? "
            "Para empezar de cero, di: borra la conversación. Para terminar, di: detente."
        ),
        "cleared": "He borrado nuestra conversación. ¿De qué quieres hablar?",
        "goodbye": "Saliendo del modo Chat G.P.T.",
        "error": "Lo siento, no he podido hacerlo. Inténtalo de nuevo.",
        "timeout": "La respuesta ha tardado demasiado. Inténtalo de nuevo, o haz una pregunta más corta.",
        "no_key": "Falta la clave de la API. Añádela al código de la skill y vuelve a desplegarla.",
        "quota": (
            "La API ha rechazado la petición por un límite de uso. "
            "Revisa el crédito y los límites de tu cuenta de la API."
        ),
        "api_error": "La API ha devuelto el error {code}. Consulta los detalles en los registros de la skill.",
    },
    "fr": {
        "language": "French",
        "welcome": "Mode Chat G.P.T. activé. Que voulez-vous savoir ?",
        "reprompt": "Vous pouvez poser une autre question, ou dire stop pour terminer.",
        "suggestions": "Vous pourriez demander : {0}, ou : {1}.",
        "help": (
            "Posez-moi la question que vous voulez, par exemple : pourquoi le ciel est-il bleu ? "
            "Pour repartir de zéro, dites : efface la conversation. Pour terminer, dites : stop."
        ),
        "cleared": "J'ai effacé notre conversation. De quoi voulez-vous parler ?",
        "goodbye": "Je quitte le mode Chat G.P.T.",
        "error": "Désolé, je n'ai pas réussi. Veuillez réessayer.",
        "timeout": "La réponse a pris trop de temps. Réessayez, ou posez une question plus courte.",
        "no_key": "La clé d'API est manquante. Ajoutez-la au code de la skill, puis déployez-le à nouveau.",
        "quota": (
            "L'API a refusé la demande à cause d'une limite d'utilisation. "
            "Vérifiez le crédit et les limites de votre compte API."
        ),
        "api_error": "L'API a renvoyé l'erreur {code}. Consultez les journaux de la skill pour en savoir plus.",
    },
    "de": {
        "language": "German",
        "welcome": "Chat G.P.T. Modus aktiviert. Was möchtest du wissen?",
        "reprompt": "Du kannst noch etwas fragen, oder Stopp sagen, um zu beenden.",
        "suggestions": "Du könntest fragen: {0}, oder: {1}.",
        "help": (
            "Frag mich, was du willst, zum Beispiel: Warum ist der Himmel blau? "
            "Um neu anzufangen, sag: lösche das Gespräch. Zum Beenden sag: Stopp."
        ),
        "cleared": "Ich habe unser Gespräch gelöscht. Worüber möchtest du sprechen?",
        "goodbye": "Chat G.P.T. Modus beendet.",
        "error": "Entschuldigung, das hat nicht geklappt. Bitte versuche es noch einmal.",
        "timeout": "Die Antwort hat zu lange gedauert. Versuche es noch einmal, oder stelle eine kürzere Frage.",
        "no_key": "Der API-Schlüssel fehlt. Trage ihn im Code des Skills ein und stelle den Code neu bereit.",
        "quota": (
            "Die API hat die Anfrage wegen eines Nutzungslimits abgelehnt. "
            "Prüfe das Guthaben und die Limits deines API-Kontos."
        ),
        "api_error": "Die API hat den Fehler {code} gemeldet. Details stehen in den Protokollen des Skills.",
    },
    "it": {
        "language": "Italian",
        "welcome": "Modalità Chat G.P.T. attivata. Che cosa vuoi sapere?",
        "reprompt": "Puoi fare un'altra domanda, oppure dire stop per finire.",
        "suggestions": "Potresti chiedere: {0}, oppure: {1}.",
        "help": (
            "Chiedimi quello che vuoi, per esempio: perché il cielo è blu? "
            "Per ricominciare da zero, di': cancella la conversazione. Per finire, di': stop."
        ),
        "cleared": "Ho cancellato la nostra conversazione. Di che cosa vuoi parlare?",
        "goodbye": "Esco dalla modalità Chat G.P.T.",
        "error": "Mi dispiace, qualcosa è andato storto. Riprova.",
        "timeout": "La risposta ha richiesto troppo tempo. Riprova, o fai una domanda più breve.",
        "no_key": "Manca la chiave dell'API. Aggiungila al codice della skill e fai di nuovo il deploy.",
        "quota": (
            "L'API ha rifiutato la richiesta per un limite di utilizzo. "
            "Controlla il credito e i limiti del tuo account API."
        ),
        "api_error": "L'API ha restituito l'errore {code}. Trovi i dettagli nei log della skill.",
    },
    "ja": {
        "language": "Japanese",
        "welcome": "チャットGPTモードを開始しました。何を知りたいですか？",
        "reprompt": "続けて質問できます。終わるときは、ストップと言ってください。",
        "suggestions": "たとえば、{0}、または、{1}、と聞いてみてください。",
        "help": (
            "なんでも聞いてください。たとえば、空はなぜ青いの、と聞けます。"
            "最初からやり直すには、会話をリセットして、と言ってください。"
            "終わるときは、ストップと言ってください。"
        ),
        "cleared": "これまでの会話を消しました。何について話しましょうか？",
        "goodbye": "チャットGPTモードを終了します。",
        "error": "すみません、うまくいきませんでした。もう一度お試しください。",
        "timeout": "回答に時間がかかりすぎました。もう一度試すか、短い質問にしてください。",
        "no_key": "APIキーが設定されていません。スキルのコードに追加して、もう一度デプロイしてください。",
        "quota": "利用制限のため、APIに拒否されました。APIアカウントの残高と上限を確認してください。",
        "api_error": "APIがエラー{code}を返しました。詳しくはスキルのログを確認してください。",
    },
    "hi": {
        "language": "Hindi",
        "welcome": "चैट जी पी टी मोड चालू हो गया है। आप क्या जानना चाहते हैं?",
        "reprompt": "आप एक और सवाल पूछ सकते हैं, या खत्म करने के लिए स्टॉप कहें।",
        "suggestions": "आप पूछ सकते हैं: {0}, या: {1}।",
        "help": (
            "मुझसे कुछ भी पूछें, जैसे: आसमान नीला क्यों है? "
            "नए सिरे से शुरू करने के लिए कहें: बातचीत मिटा दो। खत्म करने के लिए कहें: स्टॉप।"
        ),
        "cleared": "मैंने हमारी बातचीत मिटा दी है। आप किस बारे में बात करना चाहते हैं?",
        "goodbye": "चैट जी पी टी मोड बंद हो रहा है।",
        "error": "माफ़ कीजिए, यह नहीं हो पाया। कृपया फिर से कोशिश करें।",
        "timeout": "जवाब आने में बहुत समय लगा। फिर से कोशिश करें, या छोटा सवाल पूछें।",
        "no_key": "API key सेट नहीं है। इसे स्किल के कोड में जोड़ें और फिर से डिप्लॉय करें।",
        "quota": "इस्तेमाल की सीमा की वजह से API ने मना कर दिया। अपने API अकाउंट का क्रेडिट और लिमिट जाँचें।",
        "api_error": "API ने एरर {code} दिया। ज़्यादा जानकारी के लिए स्किल के लॉग देखें।",
    },
}

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class AnswerError(Exception):
    """A problem to tell the user about. The key is an entry in TEXTS."""
    def __init__(self, key, code=None):
        super().__init__(key)
        self.key = key
        self.code = code


def get_texts(handler_input):
    """Returns what to say in the language of the request."""
    locale = handler_input.request_envelope.request.locale or "en-US"
    return TEXTS.get(locale.split("-")[0], TEXTS["en"])


def read_reply(content):
    """Splits the model's reply into the answer and the suggested questions."""
    try:
        reply = json.loads(content)
        suggestions = [text.strip(" ¿?？.。") for text in reply.get("suggestions") or []]
        return reply["answer"], [text for text in suggestions if text]
    except (AttributeError, KeyError, TypeError, ValueError):
        # Other providers may answer in plain text instead of JSON.
        return content, []


def ask_model(chat_history, question, language):
    """Sends the question to the model. Returns the answer and the suggested questions."""
    if not api_key or api_key.startswith("YOUR_"):
        raise AnswerError("no_key")

    messages = [{"role": "system", "content": prompt.replace("{language}", language)}]
    for past_question, past_answer in chat_history:
        messages.append({"role": "user", "content": past_question})
        messages.append({"role": "assistant", "content": past_answer})
    messages.append({"role": "user", "content": question})

    data = {
        "model": model,
        "messages": messages,
        "max_completion_tokens": 800,
        "response_format": RESPONSE_FORMAT,
    }
    if reasoning_effort:
        data["reasoning_effort"] = reasoning_effort

    try:
        response = requests.post(
            api_url,
            headers={"Authorization": "Bearer " + api_key.strip()},
            json=data,
            timeout=TIMEOUT,
        )
    except requests.exceptions.Timeout:
        logger.error("The API took too long to answer")
        raise AnswerError("timeout")

    if not response.ok:
        logger.error("API error %s: %s", response.status_code, response.text)
        raise AnswerError("quota" if response.status_code == 429 else "api_error", response.status_code)

    choice = response.json()["choices"][0]
    content = choice["message"].get("content") or choice["message"].get("refusal")
    if not content or choice.get("finish_reason") == "length":
        logger.error("Incomplete reply from the API: %s", response.text)
        raise AnswerError("error")
    return read_reply(content)


class LaunchRequestHandler(AbstractRequestHandler):
    """Opens the skill."""
    def can_handle(self, handler_input):
        return ask_utils.is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        texts = get_texts(handler_input)
        handler_input.attributes_manager.session_attributes["chat_history"] = []

        return (
            handler_input.response_builder
                .speak(texts["welcome"])
                .ask(texts["reprompt"])
                .response
        )


class GptQueryIntentHandler(AbstractRequestHandler):
    """Answers a question."""
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("GptQueryIntent")(handler_input)

    def handle(self, handler_input):
        texts = get_texts(handler_input)
        session = handler_input.attributes_manager.session_attributes
        chat_history = session.get("chat_history") or []
        question = handler_input.request_envelope.request.intent.slots["query"].value

        if not question:
            speech = texts["reprompt"]
        else:
            try:
                answer, suggestions = ask_model(chat_history, question, texts["language"])
                session["chat_history"] = (chat_history + [[question, answer]])[-MAX_HISTORY:]
                # Characters like & and < break Alexa's speech markup unless they are escaped.
                speech = escape(answer)
                if len(suggestions) >= 2:
                    speech += ' <break time="0.5s"/> '
                    speech += texts["suggestions"].format(escape(suggestions[0]), escape(suggestions[1]))
            except AnswerError as error:
                speech = texts[error.key].format(code=error.code)

        return (
            handler_input.response_builder
                .speak(speech)
                .ask(texts["reprompt"])
                .response
        )


class ClearContextIntentHandler(AbstractRequestHandler):
    """Forgets the conversation."""
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("ClearContextIntent")(handler_input)

    def handle(self, handler_input):
        texts = get_texts(handler_input)
        handler_input.attributes_manager.session_attributes["chat_history"] = []

        return (
            handler_input.response_builder
                .speak(texts["cleared"])
                .ask(texts["reprompt"])
                .response
        )


class HelpIntentHandler(AbstractRequestHandler):
    """Explains what the skill does."""
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("AMAZON.HelpIntent")(handler_input)

    def handle(self, handler_input):
        texts = get_texts(handler_input)

        return (
            handler_input.response_builder
                .speak(texts["help"])
                .ask(texts["reprompt"])
                .response
        )


class CancelOrStopIntentHandler(AbstractRequestHandler):
    """Leaves the skill."""
    def can_handle(self, handler_input):
        return (ask_utils.is_intent_name("AMAZON.CancelIntent")(handler_input) or
                ask_utils.is_intent_name("AMAZON.StopIntent")(handler_input) or
                ask_utils.is_intent_name("AMAZON.NavigateHomeIntent")(handler_input))

    def handle(self, handler_input):
        return (
            handler_input.response_builder
                .speak(get_texts(handler_input)["goodbye"])
                .set_should_end_session(True)
                .response
        )


class SessionEndedRequestHandler(AbstractRequestHandler):
    """Runs when Alexa closes the session. No answer is allowed here."""
    def can_handle(self, handler_input):
        return ask_utils.is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        request = handler_input.request_envelope.request
        logger.info("Session ended: %s %s", request.reason, request.error or "")

        return handler_input.response_builder.response


class CatchAllExceptionHandler(AbstractExceptionHandler):
    """Catches any error that the other handlers did not expect."""
    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        logger.error(exception, exc_info=True)
        texts = get_texts(handler_input)

        return (
            handler_input.response_builder
                .speak(texts["error"])
                .ask(texts["reprompt"])
                .response
        )


sb = SkillBuilder()

sb.add_request_handler(LaunchRequestHandler())
sb.add_request_handler(GptQueryIntentHandler())
sb.add_request_handler(ClearContextIntentHandler())
sb.add_request_handler(HelpIntentHandler())
sb.add_request_handler(CancelOrStopIntentHandler())
sb.add_request_handler(SessionEndedRequestHandler())
sb.add_exception_handler(CatchAllExceptionHandler())

lambda_handler = sb.lambda_handler()
