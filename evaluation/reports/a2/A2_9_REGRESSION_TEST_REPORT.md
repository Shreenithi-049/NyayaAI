# Regression and preservation

166 offline tests passed, comprising the original 151 and 15 derived-link tests. Run backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py".

Rechecked 61 Pass 1 and 74 A2.8 handoff references and nested batch seals, including the 2.7.11 lock. Prior preservation checks compare the B0 checksum manifest, Phase I backup database and production database by digest and application/model inventories by metadata. These checks do not rehash entire backups.
