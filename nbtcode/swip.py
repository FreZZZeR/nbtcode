# SPDX-License-Identifier: Apache-2.0
"""SWIP package builder — USB-drop SSH enable via SRM/FeatureInstaller.

Builds a SWIP TAR archive that the head unit's USB scanner recognises and processes
through the SRM (Software Repair Manager) chain.  The result is a BIN file that
enables SSH when placed on a USB stick and inserted into the car.

Two platform profiles:

  EVO (ARM/OMAP):  the loaded .so calls ``sysetshellevo --connect`` →
                   ``setk SYS_DEBUG=true`` → ``store`` → app reset.
                   After reboot the normal debug startup brings up SSH/22.

  NBT (Intel x86): the loaded .so disables ``pfctl`` and starts ``sshd -p 31``.
                   This gives temporary root SSH on TCP/31; the operator then
                   persists debug via ``setk SYS_DEBUG=0x01; store`` and
                   ECUReset to bring up permanent SSH/22.

Both profiles use component 000014AF through the SRM processing path.
The operator supplies a cross-compiled QNX shared library (``.so``).
"""
from __future__ import annotations

import io
import struct
import tarfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class SwipProfile:
    name: str
    manifest: str          # SWIP_000014AF_002_255_NNN.xml
    link_target: str       # symlink destination (/ or /var)
    link_subdir: str       # path component between manifest dir and payload root


EVO_SWIP = SwipProfile(
    name="evo",
    manifest="SWIP_000014AF_002_255_062.xml",
    link_target="/",
    link_subdir="169/908",
)

NBT_SWIP = SwipProfile(
    name="nbt",
    manifest="SWIP_000014AF_002_255_077.xml",
    link_target="/var",
    link_subdir="423/114",
)


def swip_profile(name: str) -> SwipProfile:
    key = name.strip().lower()
    if key in ("evo", "nbt_evo"):
        return EVO_SWIP
    if key in ("nbt", "hu_nbt", "id3"):
        return NBT_SWIP
    raise ValueError("unknown SWIP profile: %s" % name)


# ------------------------------------------------------------------------------- FAT12 image

def _fat12_image(size: int = 32768) -> bytes:
    """Minimal mountable FAT12 image (no files, just a valid filesystem)."""
    sector = 512
    n_sectors = size // sector
    # BPB (BIOS Parameter Block)
    bpb = bytearray(sector)
    bpb[0:3] = b"\xEB\x3C\x90"                     # jump + nop
    bpb[3:11] = b"EVOCODE "                         # OEM name
    struct.pack_into("<H", bpb, 11, sector)          # bytes per sector
    bpb[13] = 1                                      # sectors per cluster
    struct.pack_into("<H", bpb, 14, 1)               # reserved sectors
    bpb[16] = 1                                      # number of FATs
    struct.pack_into("<H", bpb, 17, 16)              # root dir entries
    struct.pack_into("<H", bpb, 19, n_sectors)       # total sectors
    bpb[21] = 0xF8                                   # media descriptor (fixed)
    struct.pack_into("<H", bpb, 22, 1)               # sectors per FAT
    struct.pack_into("<H", bpb, 24, 1)               # sectors per track
    struct.pack_into("<H", bpb, 26, 1)               # number of heads
    bpb[38] = 0x29                                   # extended boot sig
    bpb[39:43] = b"\x01\x02\x03\x04"                # volume serial
    bpb[43:54] = b"NO NAME    "                      # volume label
    bpb[54:62] = b"FAT12   "                         # filesystem type
    bpb[510:512] = b"\x55\xAA"                       # boot signature
    # FAT
    fat = bytearray(sector)
    fat[0:3] = bytes([0xF8, 0xFF, 0xFF])             # media + end-of-chain
    # root directory (empty)
    rootdir = bytearray(sector)
    # data area (pad to size)
    used = 3 * sector  # bpb + fat + rootdir
    pad = size - used
    return bytes(bpb) + bytes(fat) + bytes(rootdir) + (b"\x00" * max(0, pad))


# ------------------------------------------------------------------------------- EVO package

_EVO_DEBUG_CFG = b"parition mount /mnt/data/nav /var/.SO dos\n"


def build_evo(so_data: bytes, dos_image: Optional[bytes] = None) -> bytes:
    """Build an EVO SWIP TAR (equivalent to EVOSSH.BIN).

    *so_data*: compiled ARM EABI5 QNX shared library with ``createDbUpdate``.
    *dos_image*: optional FAT12 image; a minimal one is generated if omitted.
    """
    if dos_image is None:
        dos_image = _fat12_image()
    p = EVO_SWIP
    base = p.manifest + "/" + p.link_subdir
    return _build_tar(p, [
        (base + "/var/.SO", dos_image),
        (base + "/var/.so", so_data),
        (base + "/var/opt/nav/DebugConfig.cfg", _EVO_DEBUG_CFG),
    ])


# ------------------------------------------------------------------------------- NBT package

_NBT_SRM_CFG = (
    b"<SRM-config>"
    b"<BaseSpec><ConnectSinkRetry>3</ConnectSinkRetry></BaseSpec>"
    b"<ToolSpec>"
    b"<ActionId>1</ActionId>"
    b"<Name>/../var/opt/sys/libsrm</Name>"
    b"<Version>Default</Version>"
    b"<SinkId>3</SinkId>"
    b"<Arg>0</Arg>"
    b"</ToolSpec>"
    b"<StartupSpec><ActionId>1</ActionId></StartupSpec>"
    b"</SRM-config>"
)


def build_nbt(so_data: bytes) -> bytes:
    """Build an NBT SWIP TAR (equivalent to NBTSSH.BIN).

    *so_data*: compiled x86 QNX shared library with ``plugin_cb_main``.
    """
    p = NBT_SWIP
    base = p.manifest + "/" + p.link_subdir
    return _build_tar(p, [
        (base + "/opt/sys/libsrm.so", so_data),
        (base + "/opt/sys/srm.cfg", _NBT_SRM_CFG),
        (base + "/opt/sys/empty.so", b""),
    ])


# ------------------------------------------------------------------------------- TAR builder

def _build_tar(profile: SwipProfile, files: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    mtime = int(time.time())

    with tarfile.open(fileobj=buf, mode="w") as t:
        # 1. symlink: manifest/subdir -> link_target
        link_path = profile.manifest + "/" + profile.link_subdir
        info = tarfile.TarInfo(name=link_path)
        info.type = tarfile.SYMTYPE
        info.linkname = profile.link_target
        info.mode = 0o777
        info.mtime = mtime
        t.addfile(info)

        # 2. empty manifest marker
        info = tarfile.TarInfo(name=profile.manifest)
        info.size = 0
        info.mode = 0o777
        info.mtime = mtime
        t.addfile(info)

        # 3. payload files
        for name, data in files:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mode = 0o777
            info.mtime = mtime
            t.addfile(info, io.BytesIO(data))

    return buf.getvalue()


def validate_elf(data: bytes, arch: str) -> None:
    """Basic check that *data* is an ELF for the expected arch."""
    if len(data) < 20 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    if data[4] != 1:
        raise ValueError("expected 32-bit ELF (ELFCLASS32)")
    machine = struct.unpack_from("<H", data, 18)[0]
    if arch == "arm" and machine != 40:  # EM_ARM
        raise ValueError("expected ARM ELF (EM_ARM=40), got machine=%d" % machine)
    if arch == "x86" and machine != 3:   # EM_386
        raise ValueError("expected x86 ELF (EM_386=3), got machine=%d" % machine)
