# SPDX-License-Identifier: Apache-2.0
"""CLI root-config paths must preserve firmware line endings."""
from types import SimpleNamespace

from nbtcode import cli


def test_root_prepare_preserves_crlf(tmp_path):
    stock = (
        b"<Name>OPT_DEBUG</Name>\r\n"
        b"      <RequestState>STOP</RequestState>\r\n"
    )
    src = tmp_path / "starter.cfg"
    out = tmp_path / "patched.cfg"
    src.write_bytes(stock)

    rc = cli.cmd_root_prepare(SimpleNamespace(
        starter_cfg=str(src), out=str(out), revert=False,
    ))

    assert rc == 0
    assert out.read_bytes() == stock.replace(b">STOP<", b">RUN<")
