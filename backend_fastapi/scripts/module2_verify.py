"""Offline integration check. Run python -m scripts.module2_verify from backend_fastapi."""
from pathlib import Path
import tempfile
import json
import os

from sqlalchemy import create_engine
from app.models.translation_cache import TranslationCache
from app.services.module2_translation import translate_document
from app.services.module2 import analyze, models, model_version


def main():
    import torch
    torch.set_num_threads(2)
    output = {}
    if os.environ.get("NYAYAAI_MODULE2_MODELS"):
        predictor = models(model_version())
        text = "Section 85A applies to the petition. The appeal is dismissed."
        result = analyze(text, "judgment", predictor=predictor)
        output["model"] = dict(mode=result["mode"],sections=result["sections"],entities=result["entities"])
    with tempfile.TemporaryDirectory() as tmp:
        engine = create_engine("sqlite:///"+str(Path(tmp)/"translation.db"))
        TranslationCache.__table__.create(engine)
        try:
            for lang in ("ta","hi"):
                output[lang] = translate_document(engine,1,["The appeal is dismissed.",
                    "The plaintiff submitted Exhibit P1."],lang,"en",protected_terms=["Exhibit P1"])
                print(lang,ascii(output[lang]),flush=True)
                appeal,plaintiff = ("மேல்முறையீடு","வாதி") if lang=="ta" else ("अपील","वादी")
                assert appeal in output[lang][0] and plaintiff in output[lang][1]
                assert "Exhibit P1" in output[lang][1]
            for lang,source in (("ta","மேல்முறையீடு தள்ளுபடி செய்யப்படுகிறது."),("hi","अपील खारिज की जाती है।")):
                english = translate_document(engine,1,[source],"en",lang)[0]
                output[lang+"_input"] = {"source":source,"pivot":english,
                    "sections":analyze(source,"judgment",lang,{"S0":english})["sections"]}
                print(lang,ascii(english),flush=True)
        finally:
            engine.dispose()
            Path("module2_local/verification.json").write_text(json.dumps(output,indent=2))


if __name__ == "__main__":
    main()
