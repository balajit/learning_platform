# Gate 4 — Reconciliation and certification

Reconcile explicit identities across:
1. adapter-native evidence inventory,
2. immutable evidence archive,
3. interpreted/normalized intermediate representation,
4. canonical nodes,
5. final output package.

A source atom has exactly one terminal disposition:
`represented`, `excluded` (named policy), `unsupported`, `unresolved`, or `extraction_failure`.
Only policy-approved outcomes can certify. Unknown != absent; empty != success.
Item-level failures must feed the terminal completeness decision.
Zero canonical nodes is a valid terminal extraction outcome and still requires durable evidence,
facet outcomes, and an explicit reason.
