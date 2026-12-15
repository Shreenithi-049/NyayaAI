"""Render non-private test sentences in local Chrome and verify OCR, including Indic scripts."""
from pathlib import Path
import json
import subprocess
import tempfile
import unicodedata

import fitz
from app.services.multilingual_pdf_processor import multilingual_pdf_processor

RENDER = """
const {chromium}=require('./.phase10-tools/node_modules/playwright-core');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
   const page=await browser.newPage({viewport:{width:860,height:180},deviceScaleFactor:2});
   await page.setContent('<body style="padding:30px;font:30px Nirmala UI, sans-serif"></body>');
   await page.evaluate(text=>document.body.innerText=text,process.argv[1]);
   await page.screenshot({path:process.argv[2]});
 } finally {await browser.close();}
})();
"""


def normalize(text):
    return "".join(unicodedata.normalize("NFC",text).split()).strip(".।")


if __name__=="__main__":
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for lang,text in [("en","The appeal is dismissed."),("hi","अपील खारिज की जाती है।"),
                          ("ta","மேல்முறையீடு தள்ளுபடி செய்யப்படுகிறது.")]:
            png = Path(tmp)/(lang+".png")
            pdf = Path(tmp)/(lang+".pdf")
            subprocess.run(["node","-e",RENDER,text,str(png)],cwd="..",check=True,timeout=45)
            with fitz.open() as doc:
                page = doc.new_page(width=620,height=130)
                page.insert_image(page.rect,filename=str(png))
                doc.save(str(pdf))
            report = multilingual_pdf_processor.extract_text(str(pdf),ocr_dpi=200)
            actual = report.pages[0].text
            result[lang]=dict(original=text,recovered=actual,status=report.ocr_status,
                              exact_match=text==actual,normalized_match=normalize(text)==normalize(actual))
            print(lang,result[lang]["normalized_match"],ascii(actual))
    Path("../docs/module2/results/ocr-check.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf8")
