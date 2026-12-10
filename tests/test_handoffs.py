"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict

import httpx
import unittest
from unittest import mock

from jaxl.api.client.api.v1 import v1_apps_handoff_create
from jaxl.api.client.client import Client
from jaxl.api.client.models.org_member_role_enum import OrgMemberRoleEnum
from jaxl.api.resources.handoffs import _require_lowercase, handoffs_create


class TestRequireLowercase(unittest.TestCase):
    """Mixed case would hash to a second username, so a second user.

    Pure unit tests, no network and no credentials.
    """

    def test_lowercase_passes_through_unchanged(self) -> None:
        self.assertEqual(
            _require_lowercase("member@example.com"), "member@example.com"
        )

    def test_mixed_case_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _require_lowercase("Member@Example.com")

    def test_the_address_is_not_silently_folded(self) -> None:
        """A rejection, not a repair: the caller is told, not corrected."""
        with self.assertRaises(ValueError):
            _require_lowercase("MEMBER@EXAMPLE.COM")


class TestHandoffsCreate(unittest.TestCase):
    """What `handoffs_create` puts on the wire, and what it asks the client for."""

    def _call(self, args: Dict[str, Any]) -> Any:
        with mock.patch(
            "jaxl.api.resources.handoffs.jaxl_api_client"
        ) as client, mock.patch(
            "jaxl.api.resources.handoffs.v1_apps_handoff_create"
        ) as endpoint:
            handoffs_create(args)
        return client, endpoint

    def _valid(self) -> Dict[str, Any]:
        return {
            "owner_email": "owner@example.com",
            "member_email": "agent@example.com",
            "role": "MEMBER",
        }

    def test_both_emails_and_role_are_sent(self) -> None:
        _, endpoint = self._call(self._valid())
        body = endpoint.sync_detailed.call_args.kwargs["json_body"]
        self.assertEqual(body.org_owner_email, "owner@example.com")
        self.assertEqual(body.org_member_email, "agent@example.com")
        self.assertEqual(body.org_member_role, OrgMemberRoleEnum.MEMBER)

    def test_role_is_sent_as_the_enum_not_a_string(self) -> None:
        """A typo must fail here rather than reach the server as a 400."""
        _, endpoint = self._call(self._valid())
        body = endpoint.sync_detailed.call_args.kwargs["json_body"]
        self.assertIsInstance(body.org_member_role, OrgMemberRoleEnum)

    def test_unknown_role_is_refused_before_any_request(self) -> None:
        args = self._valid()
        args["role"] = "MANAGER"
        with self.assertRaises(ValueError):
            self._call(args)

    def test_missing_role_is_a_caller_bug(self) -> None:
        """Absent is not shorthand for MEMBER: the wire field is required."""
        args = self._valid()
        del args["role"]
        with self.assertRaises(KeyError):
            self._call(args)

    def test_no_org_id_is_preset(self) -> None:
        """`owner_email` names the organization, so `first_org_id()` is waste."""
        client, _ = self._call(self._valid())
        self.assertIs(client.call_args.kwargs["set_org_id"], False)

    def test_no_auth_token_is_required(self) -> None:
        """App credential alone: the view reads `request.auth`, never `.user`."""
        client, _ = self._call(self._valid())
        self.assertIs(client.call_args.kwargs["require_auth_token"], False)

    def test_a_mixed_case_email_costs_no_attestation(self) -> None:
        """Lowercasing is checked before the client, which attests and signs."""
        args = self._valid()
        args["owner_email"] = "Owner@Example.com"
        with mock.patch(
            "jaxl.api.resources.handoffs.jaxl_api_client"
        ) as client, mock.patch("jaxl.api.resources.handoffs.v1_apps_handoff_create"):
            with self.assertRaises(ValueError):
                handoffs_create(args)
        client.assert_not_called()


class TestWhatComesBackFromTheServer(unittest.TestCase):
    """Only `200` is a parsed shape; everything else is handed over unread.

    A 400 names the field it rejected -- a role that does not match the
    member's existing one, say -- and a 403 is uniform by design. Neither is
    for this layer to interpret, so both must survive with body intact.
    """

    def _response(self, status: int, body: Any) -> Any:
        return v1_apps_handoff_create._build_response(
            client=Client(base_url="https://example.invalid"),
            response=httpx.Response(status, json=body),
        )

    def test_the_role_is_read_back_as_an_enum(self) -> None:
        """The server's role, not the caller's -- and typed, not a string.

        It is the only statement from Jaxl about what the member IS, so a
        caller that renders its own form value instead is rendering what it
        asked for. They agree only here, on a 200.
        """
        out = self._response(
            200,
            {
                "ticket": "t",
                "organization_id": 1234,
                "member_id": 5678,
                "org_member_role": "TEAM",
            },
        )
        self.assertEqual(out.status_code, 200)
        assert out.parsed is not None
        self.assertEqual(out.parsed.org_member_role, OrgMemberRoleEnum.TEAM)

    def test_a_role_mismatch_keeps_its_status_and_body(self) -> None:
        """A role settled on an earlier handoff is refused, never applied.

        The body is shaped as DRF shapes a field error, which is a guess:
        this asserts only that the bytes survive, which holds whatever
        shape the server picks.
        """
        out = self._response(
            400,
            {
                "org_member_role": [
                    "org_member_role does not match this member's role: TEAM"
                ]
            },
        )
        self.assertEqual(out.status_code, 400)
        self.assertIsNone(out.parsed)
        self.assertIn(b"does not match this member's role: TEAM", out.content)

    def test_a_refusal_is_not_raised(self) -> None:
        """`raise_on_unexpected_status` is False, so the caller decides."""
        out = self._response(403, {})
        self.assertEqual(out.status_code, 403)
        self.assertIsNone(out.parsed)


if __name__ == "__main__":
    unittest.main()
