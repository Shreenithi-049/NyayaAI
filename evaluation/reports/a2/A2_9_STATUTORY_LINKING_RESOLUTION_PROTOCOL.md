# Statutory resolution protocol

One JSON line per locked mention, joined by document and mention ID. Source version, original status, original statute pointer and physical page with zero-based half-open Unicode offsets are retained. Join reference to the statute mention for evidence. Definition spans point to explicit parenthetical abbreviations within the same judgment. Registry keys link editions and provision IDs to Pass 1. See registry.json and the sealed inventory for paths.

- L0 detected, including unresolved or ambiguous identities.
- L1 single registry identity from normalized title, number and Act year, verified alias or explicit local definition. Year-qualified shortened Penal Code and Evidence Act forms are candidate cues. Bare titles may hide older versions.
- L2 also locates a simple section number within the matched edition. Grouped, subsection and other complex surfaces remain open.
- L3 requires independent edition verification. L4 additionally requires temporal and substantive review. Both are disabled.

Provision association uses the original pointer or a single immediately following statute mention on the same page with a short connector. A competing matched target is flagged as conflict. No cross-page propagation, frequency inference or automatic temporal inference. An imported edition ID at L1 identifies the reference inspected only.
