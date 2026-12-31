# nbtcode

> **Language:** English · [Русский](https://github.com/FreZZZeR/nbtcode/blob/main/README.ru.md) — see [TRANSLATING.md](https://github.com/FreZZZeR/nbtcode/blob/main/TRANSLATING.md) to add one.

Read, decode, sign and write the **coding** of BMW **NBT EVO** and **NBT original** head units over ENET/HSFZ —
a small, dependency-free Python library and CLI.

> 🤖 **Driven by an AI agent or a technical operator at the car — not a self-serve consumer app.**
> Each command assumes someone who can read a UDS negative-response code, connect ENET and judge
> whether a change behaved on the unit. Start at **[AGENTS.md](https://github.com/FreZZZeR/nbtcode/blob/main/AGENTS.md)**: the operating model, the
> two access planes (why coding and FSC need **no SSH**), and the risk map.

> **Scope: NBT EVO + NBT original (QNX)** — iDrive **ID3 / ID4 / ID5 / ID6**. This is **not** for MGU / **ID7+**
> (BMW OS 7/8, Linux); that is a different head unit and a different platform. See
> [docs/scope.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/scope.md).

> ⚠️ **Writing coding can brick or degrade your head unit.** Reads are safe; writes are gated,
> default to a dry run, and refuse unless the connected car's VIN matches the one you own. Always
> back up first, verify offline, and keep the backup as your revert. Use only on a car you own.

## Status

Version 0.8.x, pure-stdlib core, on PyPI (`pip install nbtcode`; the `ssh` / `crypto` extras add
paramiko / cryptography). Coding is platform-agnostic — same HSFZ wire and `BMWSigVerify` signature
on both units; `root` / SWDL / SWIP packaging selects the target with `--platform evo|nbt`. Validated
on **NBT EVO** (ARM, iDrive 5/6); **NBT original** (Intel x86, iDrive 3/4) is newer and less proven on
a real unit — see [docs/scope.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/scope.md) and the per-feature status below:

- **Coding (diagnostic plane) — proven on real data (NBT EVO).** HSFZ transport, the `BMWSigVerify`
  signature, and `read`/`decode`/`verify`/`sign`/`write`. The signer reproduces a real EVO car's own NCD
  signature **byte-for-byte** ([examples/a4a.md](https://github.com/FreZZZeR/nbtcode/blob/main/examples/a4a.md)); the same algorithm applies to NBT
  original but has **not yet been reproduced on a real NBT-original car**. `write` is **dry-run by default** and VIN-gated.
  `recover-key` rebuilds your own NCD/L3 key from your own PSdZData (reproduces the reference key exactly);
  `build-catalog` decrypts your own `.caf` → a full coordinate skeleton (1469 for CAFD `00001EF6`;
  A4A/CarPlay verified), names being a community overlay. (`recover-key`/`build-catalog` need the `crypto`
  extra + `openssl`.)
- **FSC activations, owner-CA (`fsc …`) — offline crypto proven; the owner-CA swap is now car-proven.**
  `keygen`/`mint`/`verify`/`whosigned`/`fingerprint`/`from-log`/`find-blobb`/`patch-blobb` are proven
  offline against real anchors and FSCs. The full path — swap the anchor to your key (`patch-blobb` +
  `fw install`), mint under it, store the FSC — has now run on a **real NBT EVO** whose CarPlay was "not
  for sale" on its factory anchor: the head took the minted code and CarPlay returned. Two lessons from
  it: the car-proven store used **E-Sys**, and the head **checks the car's short-VIN** in the FSC body (a
  code minted for another car is rejected). nbtcode's own `apply`/`disable` (SwtRoutine `0x0F1F`; store
  `0x07` = SWID + raw FSC, read `0x0B`, disable `0x0A`) now enter the coding session so L3 unlocks; still
  dry-run by default, VIN-gated. `read` needs no SecurityAccess.
- **Root / OPT_DEBUG (`root …`) — implemented, not yet on a live unit.** Enables the dev SSH interface by
  a diagnostic SWDL flash (`swdl.py`): version-matched `starter.cfg`, dry-run, revertible.
- **Firmware install (`fw …`, optional `[ssh]` extra) — exercised against a real QNX 6.5 head.**
  A safe file swap over the dev SSH shell (backup → upload → **byte-exact read-back** → set mode →
  rename-over → restart). Real heads ship no `wc` and keep `chmod` at `/opt/os/bin`, so the verify reads
  the whole file back and the mode is set before the rename (0.8.4) — on any mismatch it aborts with the
  live binary untouched. Rehearse the full replace in the emulator first.
  See [docs/testing.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/testing.md).
- **Head restart (`reset`).** The VIN-gated command sends ECUReset `11 01`, reports the `51 01`
  acknowledgement, and checks whether the same diagnostic endpoint answers again with the expected VIN.

## Install

```bash
pip install nbtcode                 # core: pure stdlib, no runtime dependencies
pip install "nbtcode[ssh]"          # + paramiko — for `fw` (file install over the unit's dev SSH)
pip install "nbtcode[crypto]"       # + cryptography + openssl — for recover-key / build-catalog
```

## Quickstart

```bash
export NBTEVO_OWN_VIN=<your VIN>      # the VIN of the car you own

# 1. Identify the unit (reads the SVK: BTLD + CAFD + VIN). Never assume these.
nbtcode identify --host 169.254.199.99

# 2. Back up the live coding to an NCD (do this every time — it is also your revert).
nbtcode read --host 169.254.199.99 -o backup.ncd

# See what your coding currently says, against a catalog.
nbtcode decode --ncd backup.ncd --catalog catalogs/cafd_00001ef6.json

# 3. Recover YOUR coding signing key from YOUR PSdZData (one time), then prove the signer
#    reproduces the car's own signature byte-for-byte.
nbtcode recover-key --btld 00001FFD --psdzdata /path/to/psdzdata -o key.json
nbtcode verify --ncd backup.ncd --key key.json

# 4. Edit a coding byte and re-sign offline (verified locally before anything goes to the car).
nbtcode sign backup.ncd modified.ncd --key key.json --set 0x3000,107,1,0x80,7

# 5. Write it (DRY RUN unless --commit; --commit re-checks VIN and the signature first).
nbtcode write --host 169.254.199.99 --ncd modified.ncd --key key.json --l3-key l3.json --commit

# 6. Confirm: read back and diff, and watch the HMI come up. Revert = write backup.ncd.
nbtcode read --host 169.254.199.99 -o after.ncd
```

## ENET diagnostics

```bash
nbtcode discover --bind-ip 169.254.1.10             # local ENET interface address
nbtcode identify --host 169.254.199.99              # VIN and full SVK, including SWFL
nbtcode fsc read --host 169.254.199.99 --appno 0x0143 --trace fsc.jsonl
nbtcode reset --host 169.254.199.99 --verify-timeout 60
```

Discovery labels the FEM/ZGW gateway and the head unit. The FSC trace records timings, diagnostic addresses,
session responses and NRCs in a new JSONL file. It omits the VIN, IP and FSC token bytes.
`fsc read` follows the E-Sys session sequence (`0x03`, then SWT `0x42`, then default `0x01` after the reads).
It reports `present` when GetFSC returns an `OK` routine status and FSC data.

`reset` returns success once it has both the acknowledgement and a fresh VIN reply from the selected ECU.
If either is unconfirmed, it reports which check failed. Check HMI readiness separately.

## How it works (one paragraph)

The NBT EVO re-verifies a cryptographic signature over its coding **at every boot**. A raw byte
edit reverts unless you also recompute that signature with the key the bootloader (BTLD) selects.
So a durable change is: edit the datagroups, recompute the `BMWSigVerify` signature (MD5 digest,
RSA `e=3`, BMW's word-swapped big-number encoding, stored in datagroup `0x3010`), then write both
through the authenticated UDS coding session (SecurityAccess L3, `2E` per datagroup with the
signature last, `CheckCodingSignature`, CPS, reset). The maths is in
[`nbtcode/coding.py`](https://github.com/FreZZZeR/nbtcode/blob/main/nbtcode/coding.py); the wire flow in [docs/protocol.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/protocol.md).

## Catalogs — how a raw coordinate becomes a readable parameter

`0x3000,107,bit7` means nothing until a **catalog** says it is `A4A` on your CAFD. Catalogs are
per-CAFD maps built from **your own** PSdZData with `nbtcode build-catalog` (see
[catalogs/README.md](https://github.com/FreZZZeR/nbtcode/blob/main/catalogs/README.md)). This keeps provenance clean and lets the community add
units by contributing catalogs, not code — the same code serves every NBT EVO build. To add or name
a parameter, follow **[catalogs/CONTRIBUTING.md](https://github.com/FreZZZeR/nbtcode/blob/main/catalogs/CONTRIBUTING.md)** (for people and agents).

## FSC activations (owner-CA)

Separate capability from coding: an FSC (CarPlay, nav, A4A…) is verified against a single modulus
(**blobB**) in the firmware (`e=3`/MD5), not against BMW's coding key. On a car you own you can move
that trust to your **own** key and mint FSCs under it:

```bash
nbtcode fsc keygen -o owner.json --blobb owner_blobB.bin           # your e=3 anchor
nbtcode fsc find-blobb NBTCarHU                                    # locate the installed anchor + fingerprint
nbtcode fsc whosigned --fsc a.fsc --fsc b.fsc --recover           # whose anchor is on a used unit?
nbtcode fsc patch-blobb NBTCarHU --key owner.json --backup stock_blobB.bin -o NBTCarHU.patched
nbtcode fsc mint --key owner.json --appno 0x0143 -o carplay.fsc   # binds short-VIN from $NBTEVO_OWN_VIN (or --fscs-id)
nbtcode fsc apply --fsc-dir ./fscs                                # dry-run; add --host/--l3-key/--commit to store
nbtcode fsc read  --host 169.254.199.99 --appno 0x0143            # status (safe, no SecurityAccess); labels known features
nbtcode fsc disable --host 169.254.199.99 --appno 0x0143          # dry-run; add --l3-key/--commit to disable one
```

`verify` / `parse` / `fingerprint` / `from-log` round it out. Installing the patched `NBTCarHU` is a
firmware-replace step (brick-risk): back up the stock anchor (`--backup`) and keep it to revert, and
rehearse the swap first in an emulator — see [docs/testing.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/testing.md). nbtcode can do the
install itself over SSH — `nbtcode fw install` (optional `[ssh]` extra): backup + rename-over to a new
inode, dry-run by default (`fw pull` fetches the live binary to patch, `fw revert` restores it).
That step needs a root shell on the unit — see **[docs/root-access.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/root-access.md)** for how
root/SSH is enabled (OPT_DEBUG), why it's an ENET flash and not itself an SSH operation, and its risks.

### Which features are FSC-gated

`fsc read` labels the ones nbtcode knows; any other appno prints as the bare number (it never guesses):

| appno | feature | | appno | feature |
|---|---|---|---|---|
| `0x0143` | CarPlay | | `0x00E5` | M Laptimer |
| `0x00A0` | Navi Pro | | `0x009C` | A4A / BMW Apps |
| `0x0120` | Map Europe (ID5) | | `0x009E` / `0x009F` | iSpeech / TTS |
| `0x00F0` / `0x00F1` | Navi / Map (ID4) | | `0x016E` / `0x016F` | Speech NLU / TTS |
| `0x006F` | Sat tuner | | | |

Two things that trip people up:

- **An FSC is bound twice** — to the **unit** (your anchor) *and* to the **car** (its short-VIN, the last 7
  of the VIN, carried in the FSC body). A code minted for another car is rejected. `mint` reads the short-VIN
  from `$NBTEVO_OWN_VIN` (or `--fscs-id`) — set it to the **target** car's VIN.
- **Android Auto has no FSC.** It is software (the `nbt-aad` daemon over root SSH), not a licensed feature —
  there is no appno for it. Only the factory features above are FSC-gated.

The anchor swap is a **one-time** firmware step. A swap invalidates the old anchor's codes, so re-mint every
feature you still want and `apply` them; adding more later is just `mint` + `apply`, no reflash. Power-cycle
the head after `apply` so it re-reads the new FSC.

## Custom startup animation

Use `nbtcode startup install` to install a compatible AVI and PNG in the NBT EVO
M slot and `nbtcode startup rollback` to restore both originals.
[Startup animation recipe](https://github.com/FreZZZeR/nbtcode/blob/main/docs/startup-animation.md)

## License & provenance

Apache License 2.0 — see [LICENSE](https://github.com/FreZZZeR/nbtcode/blob/main/LICENSE) and [NOTICE](https://github.com/FreZZZeR/nbtcode/blob/main/NOTICE). Apache 2.0 was chosen over MIT
for two protections it builds in, both in its **Section 3**:

- **Automatic patent license — protects users.** Every contributor grants a perpetual, royalty-free
  patent license over their contributions, so you can use the project without a later patent claim
  from the people who wrote it. (MIT is silent on patents; Apache grants them.)
- **Patent-retaliation "self-destruct" — protects the project and community.** If anyone starts
  patent litigation claiming this work infringes, their patent license to it **terminates
  automatically** as of the day they file — so patents can't be weaponised against the community
  while still enjoying the grant.

Apache's retaliation is scoped to **patent** litigation over this work; it does not revoke rights
for copyright or unrelated disputes. Broader defensive termination would be a non-standard add-on
on top of the canonical license — open an issue to discuss rather than editing `LICENSE`.

This is an independent re-implementation that vendors no third-party code — mostly clean-room, with
one module (`swdl.py`) shaped by an existing flasher's observed wire behaviour; see
[CREDITS.md](https://github.com/FreZZZeR/nbtcode/blob/main/CREDITS.md).

## Development guardrail

Committed git hooks block publishing private data and run the tests before every push.
Activate once per clone: `git config core.hooksPath hooks` (details in `hooks/README.md`).
