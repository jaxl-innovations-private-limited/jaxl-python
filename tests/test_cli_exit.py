"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import io
import unittest
from contextlib import redirect_stdout
from typing import Any, Dict, Tuple
from unittest import mock

import httpx

from jaxl.api import cli
from jaxl.api.client.api.v1 import v1_apps_handoff_create
from jaxl.api.client.client import Client


def _run(
    status: int, body: Dict[str, Any], report_failure: bool
) -> Tuple[int, str, str]:
    response = v1_apps_handoff_create._build_response(
        client=Client(base_url="https://example.invalid"),
        response=httpx.Response(status, json=body),
    )
    namespace = mock.Mock()
    namespace.func = lambda _arguments: response
    namespace._arg_keys = []
    namespace._report_failure = report_failure
    out, code, message = io.StringIO(), 0, ""
    with mock.patch.object(cli, "attest"), mock.patch(
        "argparse.ArgumentParser.parse_args", return_value=namespace
    ):
        try:
            with redirect_stdout(out):
                cli.main()
        except SystemExit as exc:
            code, message = 1, str(exc.code)
    return code, out.getvalue(), message


REFUSAL = {"detail": "That role is not valid for this member."}


class TestARefusedHandoffFails(unittest.TestCase):
    """It exited 0 before, so `jaxl ... && next` ran next after a refusal."""

    def test_a_refusal_exits_one_with_the_servers_own_body(self) -> None:
        code, out, message = _run(400, REFUSAL, report_failure=True)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("HTTP 400", message)
        self.assertIn('"detail":"That role is not valid for this member."', message)

    def test_a_success_is_unchanged(self) -> None:
        code, out, _ = _run(
            200,
            {
                "ticket": "abc",
                "organization_id": 1234,
                "org_employee_id": 5678,
                "org_member_role": "MEMBER",
            },
            report_failure=True,
        )
        self.assertEqual(code, 0)
        self.assertIn("org_employee_id=5678", out)

    def test_every_other_resource_is_untouched(self) -> None:
        """Handoff opts in; nobody else does, so nobody else changes."""
        code, out, _ = _run(400, REFUSAL, report_failure=False)
        self.assertEqual(code, 0)
        self.assertIn("AppHandoffError(", out)


if __name__ == "__main__":
    unittest.main()
