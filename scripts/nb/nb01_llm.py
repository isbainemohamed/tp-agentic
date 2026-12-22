from nb.common import M, C

NAME = "01_what_is_an_llm"
TITLE = "Step 1 - What is an LLM?"
GOALS = ["Call an LLM from ANY provider (Azure, OpenRouter, Gemini, Groq, Ollama...), free ones included", "Understand messages, tokens and temperature",
         "See the two limits that drive the rest of the course: the model is stateless and knows nothing about YOUR company"]

CELLS = [
    (M, """## The use case for the whole course
We are building the support chatbot of **NovaShop**, an online electronics shop. It must answer policy questions,
look up orders, handle refunds safely, and know when to call a human.
We start from zero: just the model."""),
    (M, """## 0. Which model am I talking to? (free options for students)
Every notebook calls `setup()`, which reads `.env`. You only need **one** key. All of these speak the same OpenAI-style API, so the code never changes:

| Provider | Cost | `LLM_MODEL` example |
|---|---|---|
| **OpenRouter** | free models (id ends in `:free`) | `openrouter:meta-llama/llama-3.3-70b-instruct:free` |
| **Gemini** (AI Studio) | free tier | `gemini:gemini-2.5-flash` |
| **Groq** | free tier, very fast | `groq:llama-3.3-70b-versatile` |
| **GitHub Models** | free with a GitHub token | `github:openai/gpt-4o-mini` |
| **Ollama** | free, runs on your laptop | `ollama:qwen2.5:7b` |
| Azure Foundry / OpenAI / Anthropic | paid | `azure`, `openai:gpt-4o-mini`, `anthropic:claude-sonnet-5-5` |

Free tiers hit rate limits. Chain them: `LLM_MODEL=groq,openrouter,ollama:qwen2.5:7b` tries each in order."""),
    (C, '''from agentic.llm import list_providers
list_providers()          # which free providers are configured, and where to get a key'''),
    (M, "OpenRouter's free catalogue changes often. Ask it which models are free *right now* (no key needed for this call):"),
    (C, '''from agentic.llm import list_openrouter_free
try:
    for m in list_openrouter_free(10): print(" ", m)
except Exception as e:
    print("(offline or blocked network)", e)'''),
    (M, """**Try it:** compare two providers on the same question. Use the `get_llm("provider:model")` factory directly (skip a line if you have no key for it).
Notice that quality, speed and style differ, but your code is identical."""),
    (C, '''from agentic import get_llm
import time
question = "In one sentence, what is a hallucination in an LLM?"
for spec in ["openrouter:meta-llama/llama-3.3-70b-instruct:free", "groq", "gemini", "ollama:qwen2.5:7b"]:
    try:
        m = get_llm(spec); t = time.time()
        answer = m.ask(question)
        print(f"{m.spec:55} {time.time()-t:4.1f}s -> {answer[:120]}")
    except Exception as e:
        print(f"{spec:55} skipped ({str(e)[:50]})")'''),
    (M, """## 1. An LLM is a next-token predictor
It was trained on a huge amount of text to predict the next piece of text. Given a conversation, it writes a plausible continuation.
That is enough to follow instructions, write, summarise, classify and reason. It is **not** a database and **not** connected to your systems."""),
    (C, '''from agentic import Message
r = llm.chat([Message("user", "Write one friendly sentence welcoming a customer to an online electronics shop.")])
print(r.text)
print("usage:", r.usage)          # input / output tokens = what you pay for'''),
    (M, """## 2. A conversation is a list of messages
Three roles: `system` (rules from the developer), `user` (the customer), `assistant` (the model). Everything the model sees is this list."""),
    (C, '''msgs = [Message("system", "You are NovaShop's support assistant. Answer in one short sentence."),
        Message("user", "Do you sell phone cases?")]
print(llm.chat(msgs).text)'''),
    (M, """## 3. Tokens
Models read **tokens** (word pieces, about 4 characters in English), not characters. Cost, speed and the context window are all counted in tokens."""),
    (C, '''from agentic.notebook import approx_tokens
for text in ["Hello", "Where is my order?", "Supercalifragilisticexpialidocious"]:
    print(f"{approx_tokens(text):3d} tokens (approx)  <- {text!r}")'''),
    (M, """## 4. Temperature = randomness
`temperature=0`: almost always the same answer (good for support). Higher: more varied (good for slogans).
*Note: some Foundry reasoning models ignore temperature; the adapter handles that.*"""),
    (C, '''for t in (0.0, 1.0):
    print(f"temperature={t}")
    for _ in range(3):
        print("  -", llm.ask("Give me a slogan for an online electronics shop, 6 words max.", temperature=t))'''),
    (M, """## 5. Limit #1: the model is stateless
Each call starts from nothing. "Memory" is **you** sending the previous messages again."""),
    (C, '''print("Without history:")
print(llm.ask("What is my name and which order is late?"))

history = [Message("user", "Hi, I'm Sam and my order 1002 is late.")]
history.append(llm.chat(history).message)
history.append(Message("user", "What is my name and which order is late?"))
print("\\nWith history:")
print(llm.chat(history).text)'''),
    (M, """## 6. Limit #2: it does not know your company
The model has never seen NovaShop's policies. Watch what it does when asked."""),
    (C, 'print(llm.ask("What is NovaShop\'s return policy for headphones? Be specific, with numbers."))'),
    (M, """**It sounds confident and is invented** (a *hallucination*). A support bot that invents a refund policy is a liability.

> Two problems, two solutions we will build:
> 1. How do we **talk to the model well**? -> prompting (step 2)
> 2. How do we give it **our knowledge and our systems**? -> context, RAG, tools (steps 3 to 9)

## Exercise
Ask the model the same policy question three times at `temperature=1`. Do the invented numbers change? What does that tell you about trusting it?"""),
]
