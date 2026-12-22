"""Output-parsing lab: see how messy LLM replies become clean data.   python scripts/parse_outputs.py

Part A runs OFFLINE on realistic messy replies (no API key needed): every extractor, then Pydantic validation.
Part B (only if an LLM is configured, or pass --live) asks the real model for structured output with self-repair.
"""
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pydantic import BaseModel, Field  # noqa: E402

from agentic.parsing import (ParseFailure, ask_model, bullet_list, choice, number, parse_model, schema_prompt,  # noqa: E402
                             xml_tag, xml_tags)


class Ticket(BaseModel):
    intent: Literal["shipping", "returns", "billing", "warranty", "other"]
    order_id: int | None = Field(None, description="order number if the customer gave one, else null")
    sentiment: Literal["positive", "neutral", "negative"]
    urgent: bool
    summary: str = Field(..., max_length=140, description="one sentence")


print("=" * 70, "\nPART A - messy replies, offline\n" + "=" * 70)

print("\n1) Label buried in a chatty sentence -> choice()")
print("  ", repr(choice("Sure! I would say this is a Shipping issue, honestly.", ["shipping", "returns", "billing"])))

print("\n2) Reasoning + answer in XML tags -> xml_tag() takes the last one")
reply = "<reasoning>Delivered 12 Dec, today 15 Jan: 34 days.</reasoning>\n<answer>no</answer>"
print("  ", xml_tags(reply, ["reasoning", "answer"]))

print("\n3) A number with units and separators -> number()")
print("  ", number("Total refund: 1,250.50 EUR"))

print("\n4) A bullet list -> bullet_list()")
print("  ", bullet_list("Steps:\n1. Check order\n2) Verify e-mail\n- Create refund"))

print("\n5) JSON in a markdown fence, with a polite intro -> parse_model()")
fenced = 'Here you go!\n```json\n{"intent": "shipping", "order_id": 1002, "sentiment": "negative", "urgent": true, "summary": "Order 1002 is late."}\n```'
print("  ", parse_model(fenced, Ticket))

print("\n6) Replies that FAIL validation (and the message an LLM would receive to repair itself):")
bad = {
    "not json at all": "I could not find a ticket.",
    "wrong label": '{"intent": "refund", "order_id": 1, "sentiment": "angry", "urgent": "yes", "summary": "x"}',
    "missing field": '{"intent": "billing", "sentiment": "neutral", "urgent": false}',
    "summary too long": '{"intent":"other","order_id":null,"sentiment":"neutral","urgent":false,"summary":"' + "x" * 200 + '"}',
}
for name, text in bad.items():
    try:
        parse_model(text, Ticket)
    except ParseFailure as e:
        print(f"   [{name}] -> {str(e)[:150]}")

print("\n7) The schema that goes into the prompt (field descriptions are instructions):")
print(schema_prompt(Ticket)[:420], "...")

if "--live" in sys.argv or any(a == "--live" for a in sys.argv[1:]):
    print("\n" + "=" * 70, "\nPART B - live model with self-repair\n" + "=" * 70)
    from agentic.notebook import setup
    llm = setup()
    for msg in ["This is the THIRD time I write! Order 1002 still not here and I need it tomorrow.",
                "Thanks, the headphones are great."]:
        trace: list = []
        t = ask_model(llm, f"Extract a support ticket from this message:\n<message>{msg}</message>", Ticket, trace=trace)
        print(f"\n{msg[:60]}...\n  -> {t}\n  attempts: {[(a, ok) for a, ok, _ in trace]}")
else:
    print("\n(Add --live to run Part B with your configured model.)")
