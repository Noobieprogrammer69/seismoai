# Resource and usage policy

Default `configs/agent-office/policy.json`: one active task, at least1500MiB available RAM and3GiB free disk before a CLI launch, two research threads, one heavy job,45-minute task budget. The CLI launcher checks available resources every two seconds and sends an interrupt only to its recorded process group when its budget is exceeded. Native resource polling is a soft guard, not a hard RAM quota; a large allocation can occur between checks. Do not assign heavy training to the default launcher until independently budgeted.

The readonly Office container has explicit384MiB/0.5CPU/64PID limits; browser verification is sequential, software-rendered and capped at768MiB/twoCPU/128PIDs. No unnecessary duplicate web/API services. No training, ingestion sweep or production build runs during browser tests. Ordinary periodic catalog sync is an existing service, not a new agent workload.

`make team-pause` prevents new claims; it does not pretend to suspend a running process. `make team-stop TASK=...` checks PID/create time/UID/owned process group and requests SIGINT; an uncooperative process remains owned/blocks new launches rather than signalling unrelated applications. External native sessions use their own Interrupt/Stop controls. No global pkill, thermal change, swap change, driver change or automatic termination of user applications.

The initial snapshot was7619MiB RAM,1745MiB available,2950MiB swap used,115GiB disk free. Later observations vary with the user's applications. Process visibility inside this session is limited; these are not a diagnosis of the prior laptop shutdown or whole-machine peak measurements. No confirmed OOM/thermal cause is asserted.

Agent Office is free software; existing Codex usage limits still apply. More subagents consume more subscription usage. Leave model/effort defaults unchanged, keep jobs narrow, avoid repeated calls and recursive delegation, and never automatically fall back to separately billed APIs. The office's displayed token count may include earlier transcript history; it is not an invoice or a measurement of this milestone's new usage.
