"""Compare raw OCR across render scales without rewriting recognized words."""
import subprocess
import tempfile
from pathlib import Path
import fitz
from scripts.module2_ocr_check import RENDER, normalize
from app.services.multilingual_pdf_processor import multilingual_pdf_processor as processor
import json

samples = ["மேல்முறையீடு தள்ளுபடி செய்யப்படுகிறது.", "ஒப்பந்தம் இன்று முடிவடைகிறது.",
           "நீதிமன்றம் மனுவை ஏற்றது.", "अपील खारिज की जाती है।", "भुगतान दस दिन में करें।"]
report = []
with tempfile.TemporaryDirectory() as tmp:
    for sentence in samples:
        png = Path(tmp)/"image.png"
        subprocess.run(["node","-e",RENDER,sentence,str(png)], cwd="..",check=True,timeout=45)
        with fitz.open() as doc:
            page = doc.new_page(width=620,height=130)
            page.insert_image(page.rect,filename=str(png))
            row = {"reference":sentence}
            for dpi in (144, 200, 250, 300):
                layer = page.get_textpage_ocr(language="eng+tam+hin",full=True,dpi=dpi,tessdata=processor._local_tessdata)
                result = page.get_text(textpage=layer).strip()
                row[str(dpi)] = result
                print(dpi,normalize(sentence)==normalize(result),flush=True)
            for folder in ("tessdata","tessdata_best"):
                layer = page.get_textpage_ocr(language="tam" if sentence in samples[:3] else "hin",
                    full=True,dpi=200,tessdata=str(Path(processor._local_tessdata).with_name(folder)))
                row[folder] = page.get_text(textpage=layer).strip()
            scan = Path(tmp)/"scan.pdf"
            doc.save(str(scan))
            result = processor.extract_text(str(scan),ocr_dpi=200)
            row["extracted"] = result.pages[0].text
            row["retry"] = result.pages[0].ocr_retried
            digital = Path(tmp)/"digital.pdf"
            render = RENDER.replace("await page.screenshot({path:process.argv[2]});",
                                    "await page.pdf({path:process.argv[2]});")
            subprocess.run(["node","-e",render,sentence,str(digital)],cwd="..",check=True,timeout=45)
            page_result = processor.extract_text(str(digital)).pages[0]
            row["digital"] = page_result.text
            row["digital_method"] = page_result.method.value
            report.append(row)
Path("../docs/citizen-ocr-probe.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
