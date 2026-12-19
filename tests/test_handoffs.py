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
from jaxl.api.client.models.app_handoff_error import AppHandoffError
from jaxl.api.resources.handoffs import _require_email, handoffs_create


class TestRequireEmail(unittest.TestCase):
    """Mixed case would hash to a second username, so a second user.

    Pure unit tests, no network and no credentials.
    """

    def test_lowercase_passes_through_unchanged(self) -> None:
        self.assertEqual(
            _require_email("member@example.com"), "member@example.com"
        )

    def test_mixed_case_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _require_email("Member@Example.com")

    def test_the_address_is_not_silently_folded(self) -> None:
        """A rejection, not a repair: the caller is told, not corrected."""
        with self.assertRaises(ValueError):
            _require_email("MEMBER@EXAMPLE.COM")

    def test_a_malformed_address_never_reaches_the_server(self) -> None:
        """The server's answer to one is a body this client cannot parse."""
        for bad in ("nope", "@example.com", "a@b", "a@b@c.com", "a b@c.com"):
            with self.subTest(bad), self.assertRaises(ValueError):
                _require_email(bad)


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
        self.assertEqual(body.org_member_role, "MEMBER")

    def test_an_applications_own_word_is_sent_through_unchanged(self) -> None:
        """Which words are legal belongs to the application, not to us.

        An application configured with its own vocabulary accepts only those
        words, and Jaxl's names stop being accepted for it -- so a client
        that checked the outgoing value against Jaxl's set would refuse the
        only words that application takes. The refusal has to come from the
        server, which answers an unrecognised word with a 400 listing the
        words it does accept.
        """
        args = self._valid()
        args["role"] = "manager"
        _, endpoint = self._call(args)
        body = endpoint.sync_detailed.call_args.kwargs["json_body"]
        self.assertEqual(body.org_member_role, "manager")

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
    """`200` and `400` are both parsed; anything else is handed over unread.

    The 400 is an `AppHandoffError`, which names the role as a field rather
    than only inside the English of `detail`. That is what these assert: the
    role arrives off that field, on a refusal as well as on a success, so a
    caller never needs a regular expression over our wording.
    """

    def _response(self, status: int, body: Any) -> Any:
        return v1_apps_handoff_create._build_response(
            client=Client(base_url="https://example.invalid"),
            response=httpx.Response(status, json=body),
        )

    def test_the_role_is_read_back_off_the_field(self) -> None:
        """The server's role, in the vocabulary the request used.

        It is the only statement from Jaxl about what the member IS, so a
        caller that renders its own form value instead is rendering what it
        asked for. No member is exempt from the settled role, the
        organization's owner included.
        """
        out = self._response(
            200,
            {
                "ticket": "t",
                "organization_id": 1234,
                "org_employee_id": 5678,
                "org_member_role": "TEAM",
            },
        )
        self.assertEqual(out.status_code, 200)
        assert out.parsed is not None
        self.assertEqual(out.parsed.org_member_role, "TEAM")

    def test_the_response_names_the_employment_row(self) -> None:
        """`org_employee_id` is the id the employee list reports, joinable.

        It replaced an AppUser id, which the first integrator matched
        against that list and found nothing: the list is keyed on the
        employment row, so the old number looked up to nobody. Asserting
        the field by name makes a regeneration that brings it back fail
        here, rather than in a partner's lookup.
        """
        out = self._response(
            200,
            {
                "ticket": "t",
                "organization_id": 1234,
                "org_employee_id": 5678,
                "org_member_role": "MEMBER",
            },
        )
        assert out.parsed is not None
        self.assertEqual(out.parsed.org_employee_id, 5678)
        self.assertFalse(hasattr(out.parsed, "member_id"))

    def test_a_role_mismatch_names_the_role_as_a_field(self) -> None:
        """A role settled on an earlier handoff is refused, never applied.

        Recovering is re-sending with the role the body names, so this
        asserts that field and not `detail`, whose wording is not a
        contract and must stay free to improve.
        """
        out = self._response(
            400,
            {
                "detail": "org_member_role does not match this member's role: PAYMENT",
                "org_member_role": "PAYMENT",
            },
        )
        self.assertEqual(out.status_code, 400)
        self.assertIsInstance(out.parsed, AppHandoffError)
        assert out.parsed is not None
        self.assertEqual(out.parsed.org_member_role, "PAYMENT")

    def test_a_refusal_with_no_role_to_report_carries_none(self) -> None:
        """One shape for every refusal, so the key is there holding null.

        A removed member is refused rather than resurrected, and no role is
        the answer to that -- a uniform body with a null in it is easier to
        consume than one whose keys depend on which refusal came back.
        """
        out = self._response(
            400,
            {
                "detail": "That member was removed from this organization.",
                "org_member_role": None,
            },
        )
        self.assertEqual(out.status_code, 400)
        self.assertIsInstance(out.parsed, AppHandoffError)
        assert out.parsed is not None
        self.assertIsNone(out.parsed.org_member_role)

    def test_a_new_org_is_refused_unless_the_owner_is_the_member(self) -> None:
        """A new tenant is opened by its own owner, or not at all.

        Without the rule one request could name an owner who has never
        heard of Jaxl and a different member, and create both: a tenant
        exists, somebody is working inside it, and the person it belongs to
        was never involved. Nothing is written. The refusal reports no role
        because no member was provisioned to have one, so it needs no new
        body -- the same `AppHandoffError` carries it with the field null.
        """
        out = self._response(
            400,
            {
                "detail": "A new organization must be created by its own owner.",
                "org_member_role": None,
            },
        )
        self.assertEqual(out.status_code, 400)
        self.assertIsInstance(out.parsed, AppHandoffError)
        assert out.parsed is not None
        self.assertIsNone(out.parsed.org_member_role)

    def test_a_refusal_is_not_raised(self) -> None:
        """`raise_on_unexpected_status` is False, so the caller decides."""
        out = self._response(403, {})
        self.assertEqual(out.status_code, 403)
        self.assertIsNone(out.parsed)


if __name__ == "__main__":
    unittest.main()
