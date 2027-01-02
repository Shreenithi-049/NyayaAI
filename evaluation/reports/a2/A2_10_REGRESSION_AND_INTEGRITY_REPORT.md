# Offline checks

173 passed including all 166 original tests and seven planning tests. Reproduce with backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py".

Verified A2.9 c68e87030f90e4c0cbbbec081b5e47b30cb0f50fc98c7caffada6ae9835c2494, A2.8 9cb1dd0718671f9ab94ed3192849093651c7f3791903b4aad2bde25edb189500 and lock 9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853. Repeated nested offline audits checked 33 final statutory references, 61 pilot references, 74 expansion references, nested batch and development pins, and derived link integrity. Pilot preservation relies on authorized manifests. No protected evaluation payloads opened, scored or rehashed. Split preservation relies on isolation and prior authorized pins.

Production database SHA-256 ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b. Existing protected-state checks cover B0 checksum manifest, Phase I backup database and production database digests, application and module inventory metadata. BGE weight digests and tokenizer/config fingerprints rechecked, other cache sizes compared. No complete backup-tree or held-out byte audit claimed.
