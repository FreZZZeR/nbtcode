# SPDX-License-Identifier: Apache-2.0
from contextlib import redirect_stderr
from datetime import datetime, timezone
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from nbtcode import cli, fsc


class TestFscDate(TestCase):
    def test_default_uses_current_utc_minute(self):
        with patch.object(fsc, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 1, 2, 3, 4, 59, tzinfo=timezone.utc)
            body = fsc.build_body(1)
            clock.now.assert_called_once_with(timezone.utc)
        self.assertEqual(body[45:], b"202601020304Z\x00\x00")

    def test_valid_dates(self):
        for date in (b"200002290000", b"202402292359", b"202612312359"):
            with self.subTest(date=date):
                self.assertEqual(fsc.build_body(1, date=date)[45:], date + b"Z\x00\x00")

    def test_invalid_dates(self):
        for date in ("", "20260101000", "202601010000Z", "20260101000X",
                     "２０２６01010000", "202602290000", "190002290000",
                     "202604310000", "202613321299", "202601012400", "202601010060"):
            with self.subTest(date=date):
                with self.assertRaises(ValueError):
                    fsc.build_body(1, date=date.encode())
                with redirect_stderr(StringIO()) as errors:
                    rc = cli.main(["fsc", "mint", "--key", "unused", "--appno", "1",
                                   "--date", date, "-o", "unused.out"])
                self.assertEqual(rc, 2)
                self.assertIn("ERROR: --date", errors.getvalue())
