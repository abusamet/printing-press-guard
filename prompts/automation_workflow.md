# Automation workflow — daily press check

1. Export or update `jobs.csv` from the job book at closing time.
2. Run: `python -m printing_press_guard audit jobs.csv --strict`
   (exit code 2 means a critical flag needs the owner tonight).
3. Owner reviews OVERDUE and READY_NOT_COLLECTED jobs first, then
   approves the EN/BN drafts for sending from the shop phone.
4. Weekly: export `--format csv`, compare receivable taka week over
   week, and chase BALANCE_DUE jobs older than the shop's own policy.
5. Before accepting a rush job, run the quote command and check paper
   stock in reams against `paper_needed_ream`.
