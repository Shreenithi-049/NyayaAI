# Storage feasibility ? 31 December 2026

Logical bytes measured from file metadata. C drive total 254,593,200,128 bytes, free 10,077,306,880 (9.39 GiB). Intel Core i7-8665U, eight logical CPUs. Windows memory API reported 15.81 GiB physical and 3.37 GiB available at one reading. CIM denied access and nvidia-smi unavailable. GPU unknown. Assume CPU processing.

## Current footprint

* backend_fastapi/uploads/judgment has 6,196,353 bytes. SQLite has 71,258,112 bytes including unrelated tables. WAL empty and shared memory 32,768 bytes at inspection. Empty acquisition lock and 48-byte cursor excluded.
* Inside SQLite, judgment_text and extracted_text use 7,178,480 and 7,136,756 UTF-8 bytes with overlaps. Chunk vectors, chunk text and document multilingual vectors together use 43,729,888 bytes. See inventory for legacy vectors. No separate active embedding file or FAISS observed. Payload excludes page overhead.
* Five model directories under ~/.cache/huggingface/hub total 7,981,021,549 logical bytes including BGE-M3 4,564,396,159, MiniLM 91,578,455 and three IndicTrans2 caches. Links may share physical allocation. backend_fastapi/module2_local totals 819,305,138 including eight safetensors files of 724,655,988 combined. Module archive 168,026,796. Evaluation dataset folder 645,512,743 including manifests.
* Adjacent NyayaAI_Backups contains Baseline_2026_12_27 at 1,274,886,819 and B0_Experimental_Baseline_2026_12_31_110048 at 1,203,098. B0 references other assets. Also exclude evaluation snapshot 71,258,112 and backend backup 12,288. No backup space assumed reclaimable.

## Additional judgments

Mean cached PDF 55,325 bytes across mixed types. Mean chosen case body 59,494 bytes across 100 populated rows. Budget one PDF and one exported text each. Divide whole DB by 143 populated bodies to allow for thin rows. Assign 305,803 bytes to multilingual search and 192,505 to remaining DB per addition including internal text copies. Temporary allowance equals 25% of combined growth plus one 77,454,465 byte working copy. No extra full backup or new model assumed. Tables in GiB. Keep 8 GiB free as a minimum planning reserve on this crowded system drive.

|Added|PDF|Text|Other DB|Search in DB|Temp + copy|Peak|Free after peak|Reserve met|
|---:|---:|---:|---:|---:|---:|---:|---:|---|
|100|0.005|0.006|0.018|0.028|0.086|0.144|9.242|yes|
|1000|0.052|0.055|0.179|0.285|0.215|0.786|8.599|yes|
|5000|0.258|0.277|0.896|1.424|0.786|3.641|5.744|no|
|10000|0.515|0.554|1.793|2.848|1.500|7.210|2.175|no|

Run future imports in batches of 100 with separate raw, provenance, validation and publication stages. Measure actual peak, failures and long scanned PDFs before increasing batch size. A 1 MiB PDF average alone adds about 0.93 GiB per thousand above this raw estimate before temporary overhead. Use a separate volume for larger runs, durable originals and independent backups. Keep B0 isolated. Batch processing limits temporary pressure but cannot offset cumulative growth. No throughput or validation capacity was tested.
