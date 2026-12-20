# Recoverable file bundles

`evocode.fw_bundle` adds a Python API for replacing a set of files using the existing
`fw.run/get/put` SSH transport. The single-file CLI commands are unchanged. This API
does not add firmware-specific targets, service restarts, remounts or a release.

The entry points are `SshRemote(client)`, `install(remote, payloads, state_dir,
backup_root=..., lock_path=...)`, `rollback(remote, state_dir)` and
`status(remote, state_dir)`. `payloads` maps absolute destination paths to bytes.
Use a unique state directory for a fresh installation; reuse the same directory to
recover that installation. `status` only reads actual bytes and metadata.

The caller must validate its artifact provenance and destination allowlist, perform
the owner-consent/live-identity gate, and choose the correct SSH node. For a pinned
SSH identity pass `known_hosts=...` to `fw.connect`; keys are loaded and unknown keys
rejected before authentication. The existing default connection policy is unchanged.

Installation saves fresh originals and their metadata locally and remotely, verifies
the complete backup set, and stages and verifies every candidate before the first
active rename. Permissions and ownership are applied to the staging files. Each
rename is checked by reading the active file back. The immutable `intent.json` and
`state.json` let recovery classify files as original, candidate or unknown even when
a rename succeeded but its acknowledgment was lost.

Rollback validates every source before changing any active file. It accepts a local
or remote original only if its hash matches the intent. It preserves backups and
refuses to overwrite unknown active bytes, symlinks or metadata. A failed recovery
retains the transaction lock and reports that reconnect and rollback are required.
Never erase a foreign or unidentified lock automatically.

The set is **not globally atomic**: only each individual same-directory rename is.
Do not restart a consumer until the whole set is verified or restored. The lock
serializes cooperating writers; it cannot prevent unrelated manual modifications.
Interrupted network access can prevent automatic recovery; retain the whole local
state directory and retry rollback after reconnection. The API requires an existing
writable destination filesystem and does not remount it.

An interrupted lock setup or release can leave an empty directory without an owner
token. It is never automatically claimed or deleted. After the operator verifies
that no other installer is running, `recover_empty_lock(remote, state_dir,
lock_path=...)` is an explicit recovery action for a recorded interrupted transaction.
It attempts only an empty-directory removal; it does not remove tokens, symlinks
or files. Recovery of the library set must then be resumed separately.

For stripped QNX images, ownership changes are skipped when UID/GID already match.
Otherwise a missing ownership tool fails before an active rename. If the `rmdir`
utility is absent, the adapter uses QNX `find -prune -type d -remove!` and verifies
that the path disappeared. Pruning prevents descent; the QNX action calls `rmdir()`
on the directory and refuses nonempty directories ([QNX 6.5 reference](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_utilities/f/find.html)).
The empty-directory operation is tested privately before the first active rename.
Stage basenames are short hashes, independent of target and transaction name length,
to fit base QNX4 filename limits; stages remain beside their active targets.

Tests use a fault-injected filesystem remote, including before/after applied renames,
disconnects, backup corruption, metadata drift and resumed operations. Actual QNX
command compatibility and SSH stdin transport remain separate integration checks.
