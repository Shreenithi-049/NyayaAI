"""Opt-in provider smoke test. Synthetic turns, deliberately empty evidence, no live research."""
from time import perf_counter
from unittest.mock import patch
from app.services.citizen_chat_service import answer_turn, CitizenChatRequest
from app.services.chat_model_service import ChatModelUnavailable

TREE = "My neighbour's tree fell on my car and damaged it. Can I file a case against them, what type of case it will be, what will I get out of it, has this happened before?"
GROUPS = [
    ["Hi."], ["How are you?"], ["What can you do?"], ["Tell me about yourself."],
    ["What is artificial intelligence?"], ["Explain machine learning in simple terms."],
    ["What is the difference between AI and machine learning?"], ["Write an email requesting leave."],
    ["What is 25 multiplied by 16?"], ["Explain Python programming."],
    ["What is NyayaAI?"], ["What features are available?"], ["What is Module 1?"], ["What is Module 2?"],
    ["How do I examine a judgment?"], ["How can I upload a PDF?"], ["How do I search in Tamil?"],
    ["What is Citation Finder?"], ["What is Argument Research?"], ["Which features are available in my dashboard?"],
    ["My car was stolen. What should I do?", "What documents do I need?", "Can I claim insurance?",
     "Can you find similar judgments?", "Explain those cases in Tamil."],
    [TREE], [TREE.split(" against")[0]+"?"], ["Someone created a deepfake video of me."],
    ["My employer terminated me without notice."], ["What is anticipatory bail?"], ["What is medical negligence?"],
    ["Can you find similar legal cases?"], ["NyayaAI என்ன செய்யும்?"], ["NyayaAI की विशेषताएँ क्या हैं?"],
    ["கார் திருடப்பட்டால் என்ன செய்ய வேண்டும்?"], ["मेरी कार चोरी हो गई है, मुझे क्या करना चाहिए?"],
    ["என் car சேதமடைந்தது. What can I do?"], ["मेरी car चोरी हो गई, what documents do I need?"],
    ["What is Module 2 and can I claim compensation for property damage?"],
]


def run(start_group=0):
    for index, group in enumerate(GROUPS):
        if index < start_group:
            continue
        role = {17:"LAWYER", 18:"LAWYER", 19:"JUDGE"}.get(index, "CIVILIAN")
        history = []
        for q in group:
            start = perf_counter()
            with patch("app.services.citizen_chat_service._retrieve_sources", return_value=[]) as search:
                try:
                    result = answer_turn(None, CitizenChatRequest(question=q, history=history), role)
                except ChatModelUnavailable as exc:
                    print(q, type(exc).__name__, flush=True)
                    if type(exc).__name__ == "ChatModelOverloaded":
                        break
                    return
            content = "\n".join(p.text for p in result.paragraphs)
            print(round(perf_counter()-start, 2), role, q, result.status, result.language,
                  [c.args[1] for c in search.call_args_list], content, result.links, sep=" | ", flush=True)
            history.extend([dict(role="user", content=q), dict(role="assistant", content=content[:1500])])


if __name__ == "__main__":
    run()
