# Pilot safety envelope

At audit 4.336 GiB available RAM, 9.763 GiB disk free. Minimum 6 GiB RAM before execution and BGE load, minimum 2 GiB while running and 2.5 GiB before MiniLM. These configurable planning floors can be raised. No execution when below threshold. Reserve 8 GiB disk plus 128 MiB margin. Database plus SQLite sidecars capped at 128 MiB at checks. The larger A2.10 estimates of 0.862 and 1.326 GiB are not pilot allocations.

Check resources between batches and sample every three seconds on CLI execution. Record Windows current and peak working set when available. Stop on breach at next safe boundary. An in-flight native call may exceed memory before returning. No continuous guarantee. No termination of other applications or pagefile edits. Recheck free space, RAM and DB alignment before resuming. Model load feasibility remains untested.
