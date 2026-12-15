# Local verification on Windows

Both models are installed on this laptop. Skip installation and training for normal use. From the repository root in two separate PowerShell windows run the following commands.

```powershell
Set-Location backend_fastapi
$env:HF_HUB_OFFLINE='1'
$env:IK_INTERACTIVE_BUDGET_PAISE='0'
$env:IK_ALLOW_DOCUMENT_RETENTION='0'
$env:NYAYAAI_MODULE2_MODELS=(Resolve-Path module2_local/opennyai-760ae7d1).Path
venv/Scripts/python run_local.py
```

```powershell
Set-Location frontend
npm.cmd start
```

Open http://localhost:3000 and sign in. Use the Windows launcher to select the selector event loop for the earlier socket accept failure. Use one server process on port 8000. Open a stored judgment and select Examine document. Check hybrid mode and source highlights. Ask for the final decision, follow with Why was that? and ask about a nonexistent exhibit. Check that an absent exhibit produces no supporting passage. For a private scan use Citizen case analysis, choose a PDF and case type, submit and examine. Compare OCR with the image.

## Test the complete navigation flow

Use the English interface for these labels. Start at [Login](http://localhost:3000/login) and open [Dashboard](http://localhost:3000/dashboard). Restart the backend after updating it and run a fresh search. Earlier responses may lack the local reader ID.

| Account | Steps under Quick Actions |
|---|---|
| Lawyer | [Advanced Research](http://localhost:3000/lawyer/advanced-research) → type words from an indexed judgment → leave Year Range at All Year Ranges → Run analysis → View judgment or Examine document on the result card |
| Citizen | [Browse judgments](http://localhost:3000/citizen/legal-repository) → Local index → type a title or issue → Search → select a result title → Examine document |
| Judge or lawyer | [Browse judgments](http://localhost:3000/repository) → Local index → type a title or issue → Search → select a result title → Examine document |
| All three | [Examine private PDF](http://localhost:3000/examine-pdf) → Click to browse → select a judgment PDF → select case type → Analyse Document → Examine document |

The original [Citizen case analysis](http://localhost:3000/citizen/case-analysis) also provides private review. Use a readable, unencrypted PDF up to 50 MB. A missing or overly long extraction may have no examination action. Compare OCR against the page image before relying on names or dates.

The reader uses `http://localhost:3000/documents/{reader_id}/read`. The shortcut appends `?examine=1`. Follow the link supplied by the result. The Indian Kanoon citation number can refer to a different record. View excerpt indicates partial content. Live hits use a separate ik- reader key. Examine document fetches the body and uses transient review. Empty or partial content cannot be examined as a complete judgment.

1. In the reader, confirm that the title and original text correspond to the search result. Allow time for the first CPU load.
2. Expand **References in original text**. Expand a name or statute to inspect its source and method. Model predictions and rule-based matches are labelled separately.
3. Open **Facts**, **Party submissions**, **Reasoning** and **Decision**. Look for **Model prediction** under classified passages. The displayed section grouping also uses rules. Sections depend on available evidence.
4. Expand **In simpler words** and its source. Use **Original passage** for the exact wording and character offsets. For evidence mentions check the recorded source, admission and reliance separately.
5. Enter **What was the final decision?** and press Enter. Compare the answer with the cited ruling. Ask **Why was that?** immediately afterward. Verify the suggested reason in context. Try **Was Exhibit Z999999 admitted?** on a judgment without that exhibit and confirm there is no supporting passage.
6. In browser Network, check GET `/api/documents/{reader_id}/reader` and POST `/api/documents/{reader_id}/intelligence` for the same numeric ID. Private review uses POST `/api/documents/upload` and `/api/documents/intelligence/private`. Avoid exporting network logs that contain private material.

## Recheck this installation

Run from backend_fastapi. The archive SHA256 was supplied separately by the user. The validation script requires the local audit inputs. Test replay requires authorized prepared files. Document and browser tests also require the original role test JSON. These commands regenerate local reports.

```powershell
$env:HF_HUB_OFFLINE='1'
$env:OMP_NUM_THREADS='2'
$env:MKL_NUM_THREADS='2'
$models='module2_local/opennyai-760ae7d1'
$hash='760ae7d19326c10228f0681bcee0ec01b024ac00f9aaf2d42a97b8f4d7df2f89'
venv/Scripts/python -m scripts.module2_validate $models ../artifacts/nyaya-module2.zip $hash
venv/Scripts/python -m scripts.module2_recheck $models
venv/Scripts/python -m scripts.module2_benchmark module2_local/opennyai-760ae7d1 --roles-test module2_local/roles.jsonl --output ../docs/module2/results/cpu-opennyai-batched.json
venv/Scripts/python -m scripts.module2_documents
venv/Scripts/python -m scripts.module2_ocr_check
```

Use Chrome, Node and playwright-core under .phase10-tools for the OCR and browser checks. Reserve the following output folder for disposable builds. The browser test uses temporary accounts and SQLite, with requests routed to loopback.

```powershell
Set-Location ../frontend
$env:BUILD_PATH='../backend_fastapi/module2_local/web-release'
$env:GENERATE_SOURCEMAP='false'
npm.cmd run build
Set-Location ../backend_fastapi
$env:MODULE2_WEB_BUILD='module2_local/web-release'
venv/Scripts/python -m scripts.module2_browser
```

For fresh offline OCR installations place eng.traineddata and hin.traineddata from [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) and tam.traineddata from [tessdata_best 4.1.0](https://github.com/tesseract-ocr/tessdata_best/tree/4.1.0) in backend_fastapi/module2_local/tessdata_best. Restart the backend. The fallback directory tessdata accepts individual packs. Review [measured errors](EVALUATION_REPORT.md) before using results.

Keep .env, model directories, ZIPs, credentials and datasets out of commits. Check git status and staged filenames before pushing. Clear notebook outputs before sharing.

## Schema checks for older installations

From backend_fastapi in PowerShell with the existing virtual environment, check the configured database and current revision. On an existing Alembic-managed installation at 20261212_01, apply the additive migration. Do not stamp, reset or downgrade an existing database to run these checks.

```powershell
venv/Scripts/python -m alembic current
venv/Scripts/python -m alembic upgrade 20261214_01
venv/Scripts/python run_local.py
```

From frontend in another terminal run npm.cmd start. New tables are also registered for the existing startup create_all path. No live migration was run during development.

## Automated checks

```powershell
# backend_fastapi
venv/Scripts/python -m unittest tests.test_module2 tests.test_module2_cloud tests.test_module2_reading tests.test_search_growth tests.test_document_reader tests.test_legal_translation tests.test_citizen_chat tests.test_hybrid_search tests.test_multilingual_search
# frontend
npm.cmd test -- --watchAll=false --runInBand MultilingualDocumentReader DocumentIntelligence DashboardOutput
```

## Reproduce the local pilots

Use Python 3.10, torch, transformers, safetensors and scikit-learn. Start in backend_fastapi. On a clean checkout fetch the data once. Existing local copies can skip the clone and sparse-checkout commands. Use the repository revision below. Keep the original license file.

```powershell
git clone --filter=blob:none --sparse https://github.com/Law-AI/semantic-segmentation.git module2_local/jurix
git -C module2_local/jurix sparse-checkout set data/text
git -C module2_local/jurix checkout 16d16b2c9bad824b527d4ffa3e94e029e282b133
venv/Scripts/python scripts/module2_jurix.py
venv/Scripts/python scripts/module2_jurix.py --limit 16
venv/Scripts/python scripts/module2_spans.py
# Use offline mode when the MiniLM snapshot in MODEL_CARD.md is cached
$env:HF_HUB_OFFLINE='1'
venv/Scripts/python scripts/module2_train.py module2_local/jurix-16.jsonl module2_local/weighted --task roles --epochs 2 --batch 8
venv/Scripts/python scripts/module2_train.py module2_local/spans.jsonl module2_local/pilot --task ner --epochs 8 --batch 4 --lr 0.00008
venv/Scripts/python scripts/module2_train.py module2_local/spans.jsonl module2_local/weighted --task ner --epochs 8 --batch 4 --lr 0.00008 --entity-weight 8 --patience 5
$env:NYAYAAI_MODULE2_MODELS='module2_local/weighted'
$env:OMP_NUM_THREADS='2'
venv/Scripts/python -m scripts.module2_verify
```

Run `venv/Scripts/python run_local.py` in this shell only for opt-in research inference. A fresh shell detects the installed OpenNyAI pair. Verification uses a temporary SQLite translation cache and requires local IndicTrans2 checkpoints and the existing translation environment. It writes module2_local/verification.json. The synthetic smoke command is `venv/Scripts/python scripts/module2_train.py tests/module2_smoke.jsonl module2_local/smoke --batch 1`. The initial smoke run predated cross-sentence batching.

## Free Colab training

1. Use the [standalone notebook](../../notebooks/NyayaAI_Module2_Colab.ipynb). It embeds the actual backend scripts. Keep .env, local documents, embeddings and application databases on the laptop.
2. Use a Hugging Face account authorized for [InLegalNER](https://huggingface.co/datasets/opennyaiorg/InLegalNER) and [InRhetoricalRoles](https://huggingface.co/datasets/opennyaiorg/InRhetoricalRoles). Check applicable terms. Create a [read token](https://huggingface.co/settings/tokens) limited to required downloads. Colab cannot reuse the laptop login automatically.
3. Open [Colab](https://colab.research.google.com/) → File → Upload notebook → select NyayaAI_Module2_Colab.ipynb. Keep the notebook and Drive private. In Secrets (key icon) create HF_TOKEN and enable access only for this notebook. Never paste credentials in cells or logs.
4. Under Runtime → Change runtime type select a free GPU such as T4 if offered. Use an account without paid compute enabled. If unavailable, stop and retry later. [Colab GPU types and quotas vary](https://research.google.com/colaboratory/faq.html). Both the notebook and training command check CUDA. No laptop driver changes are needed.
5. Review the cells and run in order. Authorize your own Google Drive mount. Reserve about 2 GiB for training state and export. Raw files stay on the temporary runtime. Compare the printed counts with results/ner-audit.json and results/roles-audit.json. These audits include the archive hashes. Investigate unexpected differences before continuing.
6. Run the NER cell followed by the roles cell. Separate processes release GPU memory between tasks. The pinned MiniLM encoder uses batches of 8 and 16 respectively, 256-token windows with 48-token overlap, BF16 when supported and FP16 with gradient scaling otherwise. Maximum five epochs, patience two, selected on development macro F1. For out-of-memory errors halve the affected batch size and use a fresh RUN directory.
7. Open My Drive → NyayaAI → module2 → minilm-opennyai-v1. Each task has a best model directory and a separate resume file. State includes epoch, batch position, model, optimizer, scaler, random states and best weights. Updates occur every 500 batches and after each epoch. After interruption rerun setup, script and converter cells using the same RUN and settings. Rerun the interrupted task, then remaining cells. Up to one checkpoint interval may repeat. Only resume your own states. Use a fresh folder after changing data or settings.
8. Examine both metrics.json files, per-class support, baseline, validation history, test metrics and role confusion matrix. Reject a model that predicts only majority classes. Evaluate regional-language transfer separately. The export cell writes nyaya-module2.zip and prints its SHA256. Confirm both evaluations completed before deployment.

Regenerate after editing source scripts with `venv/Scripts/python scripts/module2_notebook.py` from backend_fastapi. Never train the full corpora on this laptop.

## Install the best models on Windows

Open [Google Drive](https://drive.google.com/drive/my-drive) → My Drive → NyayaAI → module2 → minilm-opennyai-v1. Right-click **nyaya-module2.zip** → Download. Place it in the repository artifacts folder, keeping its filename. Preserve earlier exports separately. Copy the SHA256 from Colab. Leave the large optimizer states on Drive. Stop the backend with Ctrl+C. From the repository root run these commands in PowerShell.

```powershell
Set-Location backend_fastapi
$zip = '../artifacts/nyaya-module2.zip'
$hash = Read-Host 'Paste the SHA256 printed in Colab'
$models = 'module2_local/opennyai-v1'
venv/Scripts/python -m scripts.module2_bundle $zip $models --sha256 $hash
if ($LASTEXITCODE -ne 0) { throw 'Bundle validation failed' }
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
venv/Scripts/python -m scripts.module2_benchmark $models --output module2_local/cpu-opennyai.json
if ($LASTEXITCODE -ne 0) { throw 'CPU benchmark failed' }
$env:NYAYAAI_MODULE2_MODELS = (Resolve-Path $models).Path
venv/Scripts/python run_local.py
```

The installer checks the archive checksum, whitelist, model architecture, label mapping, evaluation presence and 4 GiB disk reserve. It refuses to overwrite an existing directory. For another version choose a new folder. The benchmark measures the two CPU passes in isolation. Add `--roles-test module2_local/roles.jsonl` if the authorized local conversion is available for a 100-passage test. The backend loads the two encoders sequentially. Other services may retain their own search or translation models. Use one backend worker.

Start the frontend and examine a stored English judgment. In the browser Network tab verify that the intelligence response mode is hybrid and check offsets against the original. Rules mode indicates fallback. The variable is scoped to this shell. Set it again before starting in a new shell. To roll back, stop the server, run `$env:NYAYAAI_MODULE2_MODELS='rules'` and restart with `venv/Scripts/python run_local.py`. Switching model folders selects a fresh analysis cache key. No reindex or migration is required to switch models.

## Search-driven repository growth

### Provider-enforced free account

This installation has an account-specific IK_FREE_ONLY_TOKEN_SHA256 in the ignored backend .env file. It binds the free-only exception to the token confirmed by the account owner. With the paid budget at zero, interactive search and full text can reach Indian Kanoon. A changed token fails closed. The fingerprint cannot verify a subscription change. Disable the exception before changing account terms. For a local-only session set `$env:IK_FREE_ONLY_TOKEN_SHA256='off'` before launching FastAPI. Keep retention disabled.

Restart FastAPI after changing settings. Under Advanced Research choose Run analysis. Try Consumer rights against defective products. Look for the provider logo, then View judgment or Examine document. Public research can send your query to Indian Kanoon. Leave out private details. Search snippets are never passed off as full judgments. An unavailable provider can leave just the local results.

### Verification and retention

See [live verification and retention status](LIVE_RESEARCH.md). Run from backend_fastapi after building the frontend in the web-release directory as above. The live test uses the current API token and may consume free credits. It never enables permanent imports.

```powershell
$env:MODULE2_WEB_BUILD='module2_local/web-release'
$env:IK_INTERACTIVE_BUDGET_PAISE='0'
$env:IK_ALLOW_DOCUMENT_RETENTION='0'
$env:IK_AUTO_IMPORT='0'
venv/Scripts/python -m scripts.module2_browser --live
```

For an offline role check omit --live. A live search requires network access. Offline model settings apply to Hugging Face downloads only.

## Manual acceptance matrix

1. In separate citizen, lawyer and judge sessions open the document reader for a stored public judgment. Select Examine document. Compare overview, sections and original passages to the source, checking offsets and any page markers. Verify role-specific defaults, keyboard navigation and narrow screens.
2. Use a private upload and a second account. Both analysis methods should return 404 to that account even after caching. Test repeated access, refresh, document edits and language switching. Verify that the same canonical cache key is reused on language changes.
3. Compare admitted but unused evidence, qualified reliance, insufficient proof, challenged exhibits, numbered issues, competing submissions, party quotations and rejected or distinguished authorities. Verify requested and awarded amounts separately. Missing extraction cannot establish a gap in the underlying evidence.
4. Ask about a known exhibit and one absent from the text. Check relevance as well as source identity. Confirm injected instructions and URLs remain inert. Check that a contract or notice does not receive a judicial disposition.
5. Repeat with digital and scanned English judgments, Tamil, Hindi and mixed text in all three output languages. Have fluent reviewers compare roles, negation, identifiers, amounts and dates. Include arbitration, commercial, property and financial disputes, long judgments and interim orders. Reject unsupported conclusions. Test malformed and empty PDFs through the existing upload route and poor OCR through the reader.
6. Recheck login, search, research, lawyer discovery, chat, embedding retrieval and upload. Record failures separately from automated results.
