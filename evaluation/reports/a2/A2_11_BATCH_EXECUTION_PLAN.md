# Bounded planning

Run from the repository root. The first commands are read-only.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
$batch = 'evaluation/corpus/b1_batch.py'
& $py -B $batch status
& $py -B $batch verify
& $py -B $batch progress
foreach ($n in 25,50,100) {
    & $py -B $batch plan --docs $n --chunks 2000 --seconds 60000 --growth-mib 512
}
~~~

|Documents|New chunks|Estimated seconds|Estimated shard growth in bytes|
|---:|---:|---:|---:|
|25|221|6829|41784482|
|50|506|15194|91961854|
|100|1011|30364|183873692|

These are overlapping prefixes. The planner stops before the first whole document exceeding any ceiling and returns its ID in blocked. Estimates allow 24 seconds per pending chunk, 60 per document and one per missing MiniLM. Growth assumes 512 KiB per document, six times cleaned UTF-8 bytes and 96 KiB per pending chunk. These planning allowances differ from Pass 2(C) projections and are unmeasured. Current runnable estimate is 150,079 seconds.

## Future A2(II) only

No execution permission accompanies this release. After separate approval, review the exact plan and use its authorization value for that call. The digest binds the inventory, remaining counts, IDs and limits. It is a confirmation mechanism, not a credential. Use either execute or resume. Resume computes a new bounded prefix and can include additional documents, so review and approve it separately.

~~~powershell
$limits = @('--docs','25','--chunks','300','--seconds','9000','--growth-mib','64','--ram','6','--floor','2')
& $py -B $batch plan @limits
$approved = Read-Host 'Approved plan authorization'
& $py -B $batch execute @limits --authorization $approved
~~~

After interruption and renewed approval

~~~powershell
& $py -B $batch status
& $py -B $batch plan @limits
$renewed = Read-Host 'Newly approved plan authorization'
& $py -B $batch resume @limits --authorization $renewed
~~~
