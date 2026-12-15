import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from scripts import module2_bundle, module2_opennyai
from app.services import module2_cpu


class CloudTests(unittest.TestCase):
    def test_notebook_embeds_current_scripts_and_requires_gpu(self):
        base = Path(__file__).resolve().parents[1]
        book = json.loads((base.parent/"notebooks/NyayaAI_Module2_Colab.ipynb").read_text(encoding="utf8"))
        sources = ["".join(c["source"]) for c in book["cells"] if c["cell_type"]=="code"]
        self.assertIn("torch.cuda.is_available()",sources[0])
        scripts = set()
        for source in sources:
            if source.startswith("%%writefile "):
                header,_,body = source.partition("\n")
                name = header.split()[1]
                scripts.add(name)
                self.assertEqual(body,(base/"scripts"/name).read_text(encoding="utf8").strip())
            if not source.startswith("%"):
                compile(source,"notebook","exec")
        self.assertEqual(scripts,{"module2_train.py","module2_opennyai.py","module2_bundle.py"})
        self.assertIn("--require-gpu"," ".join(sources))

    def test_sequential_cpu_passes(self):
        calls = []
        with patch.object(module2_cpu,"_pass",side_effect=lambda path,*_:calls.append(path.name)):
            module2_cpu.predict(Path("unused"),[(0,"Text")])
            self.assertEqual(calls,["ner","roles"])
            calls.clear()
            module2_cpu.predict(Path("unused"),[(0,"Text")],judicial=False)
            self.assertEqual(calls,["ner"])

    def test_unsafe_bundle_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bundle.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("../outside","x")
            with self.assertRaises(ValueError):
                module2_bundle.install(path,Path(tmp)/"models",module2_bundle.sha(path))
            self.assertFalse((Path(tmp)/"models").exists())

    def test_preserve_holdout_and_reject_ambiguous_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root/"InRhetoricalRoles"
            folder.mkdir()
            for split in module2_opennyai.SPLITS:
                value = dict(text=split,start=0,end=len(split),labels=["FAC"])
                row = dict(data=dict(text=split),meta=dict(group="Tax"),
                           annotations=[dict(result=[dict(value=value)])])
                rows = [row]
                if split=="train":
                    rows.extend([dict(row,data=dict(text="test")),
                                 dict(row,data=dict(text="other"),annotations=row["annotations"]*2)])
                (folder/(split+".json")).write_text(json.dumps(rows))
            module2_opennyai.convert(root,"roles")
            report = json.loads((root/"roles-audit.json").read_text())["splits"]["train"]
            self.assertEqual((report["examples"],report["earlier_partition"],report["ambiguous"]),(1,1,1))
