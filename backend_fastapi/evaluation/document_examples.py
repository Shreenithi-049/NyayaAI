"""Exercise extractive evidence and follow-ups on synthetic text, with no external services."""
from pathlib import Path
import json
from app.services.module2 import analyze
from app.services.module2_reading import respond, explanation

examples = {
    "judgment": "Facts: The delivery took place on Monday. Whether the goods arrived on time? The buyer contends that delivery was late. We find delivery was timely because the receipt records Monday. The appeal is dismissed.",
    "contract": "The buyer shall pay within 14 days. The supplier must retain the receipt.",
    "petition": "The petitioner requests an extension of time. The petitioner alleges that records were unavailable.",
    "legal_notice": "The sender demands payment within ten days. The contract was signed last year.",
}
report = {}
for kind,text in examples.items():
    result = analyze("--- Page 3 ---\n"+text,kind)
    question = "What was the final decision?" if kind == "judgment" else "What deadlines apply?"
    keys, basis = respond(result, question)
    report[kind] = dict(text=text,sections=result["sections"],explanation=explanation(result),
                        question=question,hits=keys,followup=respond(result,"Which page?",keys)[0],
                        pages=[result["sources"][key].get("page_marker") for key in keys])
Path("../docs/citizen-document-examples.json").write_text(json.dumps(report,indent=2),encoding="utf8")
