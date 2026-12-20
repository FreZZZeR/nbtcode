# SPDX-License-Identifier: Apache-2.0
"""nbtcode — BMW NBT/EVO diagnostic and offline package tooling over ENET/HSFZ.

Pure Python standard library. Live coding/flash scope remains NBT EVO / QNX (iDrive ID4/ID5/ID6);
original NBT support currently covers offline Intel/FIL package construction only. NOT MGU / ID7+
(Linux). See docs/scope.md.

The mechanism is constant across NBT EVO builds; what changes per car is data —
the BTLD-selected signing key and the per-CAFD bit catalog. Read the SVK first and
key off the unit's real BTLD + CAFD ids; never assume them.
"""

__version__ = "0.8.3"
__all__ = ["__version__"]
