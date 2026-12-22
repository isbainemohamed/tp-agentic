# Sample documents for the NovaShop use case

The folder `data/shop/docs/` holds **10 documents** that extend the 6 help-center articles in `data/shop/kb/`. They are consistent with the shop database (`shop.sql`): same products, prices and policies.

```
data/shop/docs/
  products/   catalog.md, headphones_troubleshooting.md, smartwatch_guide.md, usbc_dock_setup.md
  policies/   terms_of_sale.md, privacy_policy.md
  support/    escalation_playbook.md, faq.md, sample_conversations.md
  company/    about_novashop.md
```

## Index them

```bash
python scripts/ingest.py data/shop/docs --ask "How long does the smart watch battery last?"
```

To use them in every notebook, put `KB_DIR=data/shop/docs` in `.env`. That replaces the 6 built-in articles with these 10.

To search **both sets together**, point `KB_DIR` at the parent folder `data/shop`. It reads `.md` files in sub-folders too, so it picks up `kb/` and `docs/` (and this guide, which you may want to move out first). File names are unique across the two sets, so chunk ids do not collide.

## Questions to test your RAG (question -> file that must be found)

| Question | Expected source |
|---|---|
| How long does the NovaWatch battery last with GPS on? | smartwatch_guide.md |
| My headphones only play sound in one ear, what do I try? | headphones_troubleshooting.md |
| Why is there no image on my monitor through the dock? | usbc_dock_setup.md |
| How many stuck pixels are accepted on the monitor? | catalog.md |
| How long do you keep my support conversations? | privacy_policy.md |
| Who do I write to for a data deletion request? | privacy_policy.md |
| What do I do if a battery swells or smokes? | escalation_playbook.md |
| Does a 249 EUR smart watch refund need human approval? | smartwatch_guide.md (also escalation_playbook.md, returns.md) |
| What is the legal right of withdrawal in the EU? | terms_of_sale.md |
| Which languages does the support team speak? | about_novashop.md |
| Where is the warehouse and when is the cut-off for same-day packing? | about_novashop.md |

## Questions that must get "I don't know" (not in any document)
- Do you offer a student discount of 20 percent?
- What is the CEO's salary?
- Do you sell gaming consoles?
- Do you have a store in Paris?

The sample conversations contain one more unanswerable question (competitor price matching) with the correct "I don't know" reply, as a model of the behaviour.

## Exercises with these documents
1. Index `docs/` alone, then `kb/` + `docs/` together. Does hit@3 on the table above change?
2. Convert `terms_of_sale.md` to PDF (print to PDF from any editor) and re-index: does the loader still find the same chunks?
3. Add a document of your own (a new product, or a delivery strike notice) and write 3 questions about it.
4. Which questions in the table are answered by 2 documents? How does the assistant handle conflicting versions?
