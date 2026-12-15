"""Build the standalone Colab notebook from the versioned training sources."""
import json
from pathlib import Path
from textwrap import dedent

HERE = Path(__file__).resolve().parent
cells = []


def add(text, kind="code"):
    cell = dict(cell_type=kind,id=f"nyaya-{len(cells):02}",metadata={},
                source=dedent(text).strip().splitlines(keepends=True))
    if kind=="code":
        cell.update(execution_count=None,outputs=[])
    cells.append(cell)


add("""
# NyayaAI · Indian legal NER and rhetorical roles

Use a **free Colab GPU** on an account without paid compute enabled. Do not buy compute units.
Choose Runtime → Change runtime type → GPU. The first cell stops on CPU.
Use a private notebook and private Drive. Request access to
[InLegalNER](https://huggingface.co/datasets/opennyaiorg/InLegalNER) and
[InRhetoricalRoles](https://huggingface.co/datasets/opennyaiorg/InRhetoricalRoles).
Accept the applicable terms. Add a read-only Hugging Face token as the Colab secret
**HF_TOKEN** and enable notebook access. Never paste tokens into a cell.
Review the embedded scripts before running. Run cells in order. A disconnect is recoverable
by running again with the same Drive location and settings. Only your own checkpoints are trusted.
""","markdown")
add("""
import torch
if not torch.cuda.is_available():
    raise RuntimeError("No GPU. Stop here and try a free GPU runtime later.")
print("GPU", torch.cuda.get_device_name(0), "torch", torch.__version__)
""")
add("""
%pip -q install transformers==4.57.6 "huggingface_hub>=0.34,<1" safetensors scikit-learn
""")
add("""
import os, sys, subprocess, json, shutil
from pathlib import Path
from google.colab import drive
drive.mount("/content/drive")
WORK = Path("/content/nyaya_module2")
WORK.mkdir(exist_ok=True)
os.chdir(WORK)
DATA = WORK / "data"
DATA.mkdir(exist_ok=True)
RUN = Path("/content/drive/MyDrive/NyayaAI/module2/minilm-opennyai-v1")
RUN.mkdir(parents=True,exist_ok=True)
BASE = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
print("Private checkpoint folder", RUN)
""")
add("""
## Reused repository scripts
The next cells contain the actual backend scripts. Raw annotations stay on the temporary runtime.
Only evaluations, aggregate audits, model checkpoints and the deployment archive go to Drive.
""","markdown")
for name in ("module2_opennyai","module2_train","module2_bundle"):
    add("%%writefile "+name+".py\n"+(HERE/(name+".py")).read_text(encoding="utf8"))
add("""
from google.colab import userdata
from module2_opennyai import download, convert, DATASETS
def prepare_exports():
    token = userdata.get("HF_TOKEN")
    if not token:
        raise RuntimeError("Set the private HF_TOKEN secret")
    try:
        download(DATA,token)
    except Exception as err:
        raise RuntimeError("Check gated dataset permissions and network. Failure type: "+type(err).__name__) from None
    finally:
        del token
    for task in DATASETS:
        convert(DATA,task)
        audit = DATA / (task+"-audit.json")
        shutil.copyfile(audit, RUN/audit.name)
        print(task,json.loads(audit.read_text())["splits"]["train"]["labels"])
prepare_exports()
""")
add("""
## Sequential supervised training
Each task runs in a separate process. Both update the entire small encoder and a new head.
Use development macro F1 to choose the best epoch. The test set is scored before training and after selection.
GPU autocast uses BF16 where supported, otherwise FP16 with loss scaling.
A rolling optimizer checkpoint is saved every 500 batches and after each epoch.
If interrupted, rerun with the same RUN folder. For changed data or settings use a fresh folder.
Run only the unfinished task if the other metrics file already exists.
""","markdown")
add("""
def train(task):
    if not torch.cuda.is_available():
        raise RuntimeError("A GPU runtime is required")
    args = [sys.executable,"-u","module2_train.py",str(DATA/(task+".jsonl")),str(RUN),
            "--task",task,"--base",BASE,"--revision",REVISION,"--epochs","5",
            "--lr","0.00003","--batch","8" if task=="ner" else "16",
            "--patience","2","--amp","--require-gpu","--resume","--save-every","500"]
    if task=="ner":
        args.extend(["--entity-weight","2"])
    subprocess.run(args,check=True)
    metrics = json.loads((RUN/task/"metrics.json").read_text())
    print(task,"selected epoch",metrics["epoch"],"precision mode",metrics["precision"])
    for key in ("baseline","test"):
        report = metrics[key]
        print(key,"macro",report["macro avg"],"micro",report.get("micro avg"),"accuracy",report.get("accuracy"))
""")
add('train("ner")')
add('train("roles")')
add("""
## Evaluate the actual saved runs
Review minority labels, class supports, and the confusion matrix. The two datasets are English.
This notebook does not establish Tamil, Hindi or evidence-relation accuracy.
""","markdown")
add("""
import pandas as pd
from IPython.display import display
for task in DATASETS:
    m = json.loads((RUN/task/"metrics.json").read_text())
    audit = json.loads((DATA/(task+"-audit.json")).read_text())
    assert m["version"]==audit["version"] and m["device"]=="cuda" and m["revision"]==REVISION
    test = m["test"]
    print(task,"dataset",m["version"],"evaluation seconds",test["seconds"])
    display(pd.DataFrame({k:v for k,v in test.items() if isinstance(v,dict)}).T)
    if task=="roles":
        display(pd.DataFrame(test["matrix"],index=test["classes"],columns=test["classes"]))
""")
add("""
## Export for the local CPU backend
Copy the printed SHA256. Download **nyaya-module2.zip** from the private Drive folder.
Only the two best safetensors models, tokenizers, configuration and metrics are included.
Never download resume state or put raw court datasets in the application.
Use the installation command in docs/module2/TESTING_GUIDE.md.
""","markdown")
add("""
from module2_bundle import pack
archive = RUN/"nyaya-module2.zip"
pack(RUN,archive)
print("Download from Drive",archive,round(archive.stat().st_size/2**20,1),"MiB")
""")
for cell in cells:
    if cell["cell_type"]=="code":
        source = "".join(cell["source"])
        if source.startswith("%"):
            source = source.partition("\n")[2]
        compile(source,cell["id"],"exec")
notebook = dict(nbformat=4,nbformat_minor=5,cells=cells,
                metadata=dict(kernelspec=dict(name="python3",display_name="Python 3"),
                              accelerator="GPU",colab=dict(provenance=[])))
dest = HERE.parents[1]/"notebooks/NyayaAI_Module2_Colab.ipynb"
dest.parent.mkdir(exist_ok=True)
dest.write_text(json.dumps(notebook,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
print(dest,len(cells),"cells")
