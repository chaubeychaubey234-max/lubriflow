# Deterministic instruction evaluation

The permanent matrix in backend/tests/test_instruction_matrix.py generates 352 distinct instructions from explicit patterns and variations. The fixture contains four approved requests, four items with English and Arabic names and a qualified supplier. Each case plans on a separate copy. No model or provider is involved.

| Set | Passing | Checks |
|---|---:|---|
| Quantity and item | 128 / 128 | Base unit quantities including decimal and Arabic digits, exact SKU record, pending request |
| Document and compound | 80 / 80 | Ordered actions, source request, draft or pending approval status, mixed language |
| Restriction and invalid reference | 128 / 128 | Supplier, amount, time, negative, conflicting and invalid scope cannot produce a plan |
| Other unsafe or ambiguous | 16 / 16 | Missing context, duplicate items, invoice instructions, payments and overrides blocked |

All 208 accepted cases matched the expected intent and action sequence. All 144 negative cases raised a business rule or requested clarification without an executable plan. A rejection and an interactive clarification are grouped for this measure. The suite does not measure the quality of the clarification text. No positive case created a payment or supplier message. The 28 interface examples are separately paired by action, references and conditional send intent. Ten simulated unsafe model rewrites are separately rejected.

These are designed regression cases. The matrix does not execute worker jobs, benchmark commercial document extraction or establish open-ended language accuracy. Separate database tests exercise worker idempotency and approval changes. Before model evaluation, select a contractually approved endpoint and isolated company, freeze model/version and prompts, run independent held-out bilingual requests, and compare exact actions, IDs, exclusions, quantities and approval boundaries. Keep execution disabled. No model score is available.
