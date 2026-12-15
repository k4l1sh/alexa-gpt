# Alexa GPT

[![Tests](https://github.com/k4l1sh/alexa-gpt/actions/workflows/tests.yml/badge.svg)](https://github.com/k4l1sh/alexa-gpt/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An open-source Alexa skill that lets you talk to ChatGPT on your Echo.

> [!IMPORTANT]
> **Already using this skill?** OpenAI [shuts down `gpt-4o-mini`](https://developers.openai.com/api/docs/deprecations), the old default model, on January 14, 2027. The skill stops answering on that day unless you [update it](#update-an-older-version).

<div align="center">
  <img src="images/test.png" alt="A conversation with the skill in the Alexa simulator" />
</div>

- **Real conversations.** The skill remembers your last 10 questions, so you can ask follow-ups.
- **Eight languages.** It speaks English, French, German, Hindi, Italian, Japanese, Portuguese or Spanish, matching the language of your skill.
- **Suggested questions.** Each answer comes with two ideas for what to ask next.
- **Your own accounts.** It runs in your Amazon developer account with your own API key.

## Before you start

- An [Amazon Developer account](https://developer.amazon.com/), the same one your Echo uses.
- An [OpenAI API key](https://platform.openai.com/api-keys) with credit. The default model isn't in the API's free tier, and a ChatGPT subscription doesn't include API credit.

## Set up the skill

The screenshots show an older version, where the skill was called "chat".

### 1. Create it
In the [Alexa Developer Console](https://developer.amazon.com/alexa/console/ask), click "Create Skill". Name it "Chat Bot" and choose your language as the primary locale.

![name your skill](images/name_your_skill.png)

### 2. Choose the type
Choose "Other" and then "Custom".

![type of experience](images/type_of_experience.png)

![choose a model](images/choose_a_model.png)

### 3. Choose the hosting
Choose "Alexa-hosted (Python)".

![hosting services](images/hosting_services.png)

### 4. Import this repository
Click "Import Skill", paste `https://github.com/k4l1sh/alexa-gpt.git` and click "Import".

![import](images/import_git_skill.png)

### 5. Check the name you will say
In the "Build" tab, open "Invocations" and check that the name is "chat bot". You can choose another one, but it needs at least two words: Alexa doesn't accept one-word names unless they are your own brand. Then click "Build Model".

### 6. Add your API key
In the "Code" tab, open `lambda_function.py` and replace `YOUR_API_KEY` with your key. Click "Save" and then "Deploy".

![openai_api_key](images/api_key.png)

### 7. Turn it on
In the "Test" tab, set "Skill testing" to "Development". You don't need to publish the skill: in development, it only works on devices that use your own Amazon account.

![development_enabled](images/development_enabled.png)

### 8. Talk to it
Say "Alexa, open chat bot" and ask anything. Say "clear the conversation" to start fresh, or "stop" to leave.

<details>
<summary><b>Set it up by hand instead of importing</b></summary>

1. In step 4, choose "Start from Scratch" and click "Create Skill".
2. In the "Build" tab, open "JSON Editor". Replace everything with the file for your language from the [models](models) folder, such as [en-US.json](models/en-US.json) or [pt-BR.json](models/pt-BR.json).
3. Click "Build Model".
4. In the "Code" tab, replace `requirements.txt` and `lambda_function.py` with the ones in the [lambda](lambda) folder.
5. Continue from step 6.

![template](images/select_template.png)

![json_editor](images/intents_json_editor.png)

</details>

## Update an older version

1. In the [Alexa Developer Console](https://developer.amazon.com/alexa/console/ask), open your skill and go to the "Code" tab.
2. Copy your API key from `lambda_function.py`. Then replace that file with the [new one](lambda/lambda_function.py) and put your key back.
3. Click "Save" and then "Deploy".
4. To use "clear the conversation", also replace the JSON in "Build" > "JSON Editor" with the file for your language from the [models](models) folder, and click "Build Model". This changes the invocation name to "chat bot", so change it back first if you prefer yours.

## Settings

They are at the top of [lambda_function.py](lambda/lambda_function.py). If you run the function in your own AWS account, you can use environment variables instead.

| Setting | Environment variable | Default | What it does |
|---|---|---|---|
| `api_key` | `OPENAI_API_KEY` | | Your API key |
| `model` | `OPENAI_MODEL` | `gpt-6-luna` | The [model](https://developers.openai.com/api/docs/models) that answers |
| `reasoning_effort` | `OPENAI_REASONING_EFFORT` | `none` | How much the model thinks first. More thinking means slower answers |
| `api_url` | `OPENAI_API_URL` | OpenAI | Where the questions go |
| `prompt` | | | The assistant's personality and rules |

### Use another provider

Providers with an API that is compatible with OpenAI's Chat Completions should also work. For example, for [Gemini](https://ai.google.dev/gemini-api/docs/openai):

```python
api_key = "the key from Google AI Studio"
model = "gemini-3.8-flash"
api_url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
```

## Problems and solutions

**"There was a problem with the requested skill's response."** This is Alexa's message for any failure. The real error is in the "Code" tab, under "CloudWatch Logs".

**The API refused the request because of a usage limit (error 429).** Your API account has no credit or reached its limit. Check your [billing](https://platform.openai.com/settings/organization/billing/overview) and your [limits](https://platform.openai.com/settings/organization/limits).

**The API returned error 403 or 404.** Your account can't use the model in `model`. Choose another one, or allow it in the settings of your OpenAI project.

**The answer took too long.** Alexa waits about 8 seconds for a skill. Keep `reasoning_effort` at `none` and use a fast model.

**It works in the simulator but not on the Echo.** The Echo must use the same Amazon account as your developer account, and the same language as the skill.

## Costs

You pay OpenAI for each question, at the [price of the model](https://developers.openai.com/api/docs/pricing). If you run the function in your own AWS account, AWS may charge you too.

## Contributing

Issues and pull requests are welcome, especially corrections to the translations in `TEXTS`.

```bash
pip install -r lambda/requirements.txt
python -m unittest discover -s tests
```

To ask a question through the real API without an Echo:

```bash
OPENAI_API_KEY=your-key python tests/try_skill.py "why is the sky blue?" en-US
```

Never put your API key in a pull request. If that happens, [revoke it](https://platform.openai.com/api-keys) right away: closing the pull request doesn't hide it.
