# Review and approval transitions

## Changing a selection

Start from an immutable working decision and the same input generation.
Supply the server-verified reviewer, reason and a fresh key for each
logical action. A retry with the same command and key returns the
original child, even after a newer revision exists. A different use
of the key conflicts. Refresh a stale base before submitting a new
action.

1. Read the original evidence, knowledge snapshot, report and search
   parameters. Check the input context, native ledger and decision hash.
2. Choose a single eligible alternative for a required function or clear
   an existing choice. Its function owns the selection, including every
   instance. Neither the original claims nor the existing decision change.
3. Recompute from all roots. The choice constrains alternatives for an
   active demand. The rest of the family stays visible and all hard checks
   still apply. Clearing leaves the slot empty. A mandatory empty slot
   blocks approval until resolved. When a parent changes, an unsupported
   conditional child disappears. A separately required child remains.
4. Compare the original and fresh selection maps, checks, active rules
   and requirements. Follow the union of previous and new guarded edges
   to identify other affected functions. Recompute all checks, including
   resources and global coverage, even when a function is outside the
   difference list.
5. A preview stops here. A submission locks the order, rechecks the
   expected state, and commits a new revision, evidence, impact, report
   and audit event atomically. An earlier approval does not transfer.

The audit event records who, when, why, the original parent and the
command parameters. The new evidence includes the previous configuration
and its replacement or explicit clear. An inspection can trace both
records by command digest.
