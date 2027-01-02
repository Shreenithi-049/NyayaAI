# Local hardware and runtime

Windows build 10.0.26300 (AMD64). Intel(R) Core(TM) i7-8665U CPU @ 1.90GHz, 4 physical cores and 8 logical processors. Windows physical memory 15.81 GiB, 4.03 GiB available at observation. CIM denied access. Used Windows topology, memory APIs and registry instead. Display driver ['Intel(R) UHD Graphics 620']. Dedicated and available VRAM unknown. No nvidia-smi found. Installed PyTorch reports no CUDA build. Budget for CPU.

backend_fastapi/venv/Scripts/python.exe running Python 3.10.11 (tags/v3.10.11:7d4cc5a, Apr  5 2023, 00:38:17) [MSC v.1929 64 bit (AMD64)]. SQLite 3.40.1. Package versions {'numpy': '1.26.4', 'torch': '2.14.1', 'sentence-transformers': '2.7.0', 'transformers': '4.57.6', 'tokenizers': '0.22.2', 'SQLAlchemy': '2.0.30', 'PyMuPDF': '1.24.3', 'faiss-cpu': 'not found', 'pyarrow': '25.0.1'}.

C drive 237.11 GiB total, 9.788 GiB free, 1.788 GiB above reserve. All relevant roots share this volume. backend_fastapi/module2_local 781.35 MiB. Hugging Face hub under ~/.cache/huggingface/hub, logical bytes below. Links can share allocations.

- models--ai4bharat--indictrans2-en-indic-dist-200M 1,106,590,158
- models--ai4bharat--indictrans2-indic-en-dist-200M 921,516,798
- models--ai4bharat--indictrans2-indic-indic-dist-320M 1,296,939,979
- models--BAAI--bge-m3 4,564,396,159
- models--sentence-transformers--all-MiniLM-L6-v2 91,578,455

BGE refs/main 5617a9f61b028005a4858fdac845db406aefb181. Weight SHA-256 by relative snapshot path

- snapshots\5617a9f61b028005a4858fdac845db406aefb181\pytorch_model.bin b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38
- snapshots\9a0624b896d81da7492a910ffa53731274b6cf3d\model.safetensors 993b2248881724788dcab8c644a91dfd63584b6e5604ff2037cb5541e1e38e7e

SQLite files and sidecars in bytes {'nyayaai.db': 71258112, 'nyayaai.db-shm': 32768, 'nyayaai.db-wal': 0, 'nyayaai.db.acquisition.db.lock.db': 0, 'nyayaai.db.public-cursor.json': 48, 'nyayaai_backup.db': 12288}. No separate active FAISS index located. Measurement JSON records tokenizer and configuration digests. Neither cached revision proves the weight revision used to create B0 rows.
