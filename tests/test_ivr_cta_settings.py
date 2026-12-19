"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Optional

import unittest
from unittest import mock

from jaxl.api.client.types import UNSET, Unset
from jaxl.api.resources.ivrs import (
    _menu_cta,
    _menu_settings,
    ivrs_create,
    ivrs_options_create,
    ivrs_update,
)


def merged_settings(
    args: Dict[str, Any],
    current: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """The settings built for a request, with the UNSET case failing the test.

    `_menu_settings` answers UNSET when nothing was asked for, which only one
    test wants; the rest are about what the mapping holds.
    """
    settings = _menu_settings(args, current)
    assert isinstance(settings, dict)
    return settings


class TestMenuSettings(unittest.TestCase):
    """Pre-CTA and post-CTA map onto IVR setting names.

    Pure unit tests, no network and no credentials.
    """

    def test_no_flags_sends_no_settings(self) -> None:
        """UNSET keeps `settings` out of the request body entirely."""
        self.assertIsInstance(_menu_settings({"message": "Hello"}), Unset)

    def test_pre_cta_url_maps_to_callback_url(self) -> None:
        settings = merged_settings(
            {
                "pre_cta_url": "https://example.com/guard",
                "phone": "+919000000000",
            }
        )
        self.assertEqual(
            settings,
            {
                "callback_url": "https://example.com/guard",
                "cta": {"phone_number": "+919000000000"},
            },
        )

    def test_post_cta_url_maps_to_status_callback_url(self) -> None:
        settings = merged_settings({"post_cta_url": "https://example.com/ended"})
        self.assertEqual(
            settings,
            {"status_callback_url": "https://example.com/ended"},
        )

    def test_both_hooks_with_methods(self) -> None:
        settings = merged_settings(
            {
                "phone": "+919000000000",
                "pre_cta_url": "https://example.com/guard",
                "pre_cta_method": "GET",
                "post_cta_url": "https://example.com/ended",
                "post_cta_method": "POST",
            }
        )
        self.assertEqual(
            settings,
            {
                "callback_url": "https://example.com/guard",
                "callback_url_method": "GET",
                "status_callback_url": "https://example.com/ended",
                "status_callback_url_method": "POST",
                "cta": {"phone_number": "+919000000000"},
            },
        )

    def test_pre_cta_method_without_url_is_rejected(self) -> None:
        """Refused by the API too, but without a message to go on."""
        with self.assertRaises(ValueError):
            _menu_settings({"pre_cta_method": "GET"})

    def test_post_cta_method_without_url_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _menu_settings({"post_cta_method": "POST"})

    def test_the_two_hooks_are_validated_independently(self) -> None:
        """A pre-CTA URL does not make a post-CTA method valid."""
        with self.assertRaises(ValueError):
            _menu_settings(
                {
                    "pre_cta_url": "https://example.com/guard",
                    "post_cta_method": "POST",
                }
            )


class TestMenuCta(unittest.TestCase):
    """The immediate CTA is shaped for the API."""

    def test_no_cta_flag(self) -> None:
        self.assertIsNone(_menu_cta({"message": "Hello"}))

    def test_phone(self) -> None:
        self.assertEqual(
            _menu_cta({"phone": "+919000000000"}),
            {"phone_number": "+919000000000"},
        )

    def test_devices(self) -> None:
        self.assertEqual(_menu_cta({"devices": [11, 22]}), {"devices": [11, 22]})

    def test_appusers(self) -> None:
        self.assertEqual(_menu_cta({"appusers": [7]}), {"appusers": [7]})

    def test_teams_become_collections(self) -> None:
        """`--teams` is `collections` on the wire."""
        self.assertEqual(
            _menu_cta({"teams": [3]}),
            {"collections": {"collection_ids": [3], "type": 2}},
        )

    def test_webhook(self) -> None:
        self.assertEqual(
            _menu_cta({"webhook": "https://example.com/cta"}),
            {"webhook": "https://example.com/cta"},
        )


class TestPreCtaNeedsACta(unittest.TestCase):
    """Pre-CTA guards a CTA, so it is refused without one.

    A pre-CTA URL with no CTA to guard is never called during the call, so
    accepting it would leave the caller with a silent no-op.
    """

    def test_pre_cta_url_without_a_cta_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            _menu_settings({"pre_cta_url": "https://example.com/guard"})

    def test_every_cta_type_satisfies_it(self) -> None:
        ctas: List[Dict[str, Any]] = [
            {"phone": "+919000000000"},
            {"devices": [11]},
            {"appusers": [7]},
            {"teams": [3]},
            {"webhook": "https://example.com/cta"},
        ]
        for cta in ctas:
            settings = merged_settings(
                {"pre_cta_url": "https://example.com/guard", **cta}
            )
            self.assertIn("cta", settings)

    def test_post_cta_needs_no_cta(self) -> None:
        """Status callback is its own section, independent of any CTA."""
        settings = merged_settings(
            {
                "post_cta_url": "https://example.com/ended",
                "post_cta_method": "GET",
            }
        )
        self.assertEqual(
            settings,
            {
                "status_callback_url": "https://example.com/ended",
                "status_callback_url_method": "GET",
            },
        )


class TestSpeakGreeting(unittest.TestCase):
    """`speak_greeting` decides whether the greeting precedes the CTA."""

    def test_default_sends_nothing(self) -> None:
        """Omitting the key leaves the server on its own `True` default."""
        settings = merged_settings({"phone": "+919000000000"})
        self.assertNotIn("speak_greeting", settings)

    def test_flag_turns_it_off(self) -> None:
        settings = merged_settings(
            {"phone": "+919000000000", "no_speak_greeting": True}
        )
        self.assertIs(settings["speak_greeting"], False)

    def test_without_a_cta_it_is_refused(self) -> None:
        """Ordering the greeting around a CTA needs a CTA to order it around."""
        with self.assertRaises(ValueError):
            _menu_settings({"no_speak_greeting": True})


class TestCallerInput(unittest.TestCase):
    """`ask_for_input` collects digits before the CTA; `confirm_input` repeats."""

    PHONE: Dict[str, Any] = {"phone": "+919000000000"}

    def test_prompt_is_sent_verbatim(self) -> None:
        """The ", followed by star sign" suffix is the server's to add."""
        settings = merged_settings(
            {**self.PHONE, "ask_for_input": "Please enter your input"}
        )
        self.assertEqual(settings["ask_for_input"], "Please enter your input")

    def test_confirm_input(self) -> None:
        settings = merged_settings(
            {**self.PHONE, "ask_for_input": "Enter PIN", "confirm_input": True}
        )
        self.assertIs(settings["confirm_input"], True)

    def test_default_sends_no_confirm_key(self) -> None:
        """False is the server's default, so the key stays off the wire."""
        settings = merged_settings({**self.PHONE, "ask_for_input": "Enter PIN"})
        self.assertNotIn("confirm_input", settings)

    def test_confirm_without_a_prompt_is_refused(self) -> None:
        """Refused by the API too; caught here for a clearer message."""
        with self.assertRaises(ValueError):
            _menu_settings({**self.PHONE, "confirm_input": True})

    def test_asking_without_a_cta_is_refused(self) -> None:
        """Input collected with no CTA to hand it to fails during the call."""
        with self.assertRaises(ValueError):
            _menu_settings({"ask_for_input": "Enter PIN"})


class TestIvrsCreateForwardsSettings(unittest.TestCase):
    """`ivrs_create` must carry the settings onto the request body."""

    # pylint: disable=no-self-use
    def _captured_body(self, args: Dict[str, Any]) -> Dict[str, Any]:
        with mock.patch(
            "jaxl.api.resources.ivrs.jaxl_api_client", return_value=mock.Mock()
        ), mock.patch("jaxl.api.resources.ivrs.v1_ivr_create") as endpoint:
            ivrs_create(args)
        json_body = endpoint.sync_detailed.call_args.kwargs["json_body"]
        return dict(json_body.to_dict())

    def test_without_flags_the_payload_is_unchanged(self) -> None:
        """Regression guard: every caller that predates pre/post-CTA."""
        body = self._captured_body({"message": "Hello", "hangup": False})
        self.assertEqual(body, {"name": "Hello", "hangup": False})
        self.assertNotIn("settings", body)

    def test_settings_are_forwarded(self) -> None:
        body = self._captured_body(
            {
                "message": "Hello",
                "phone": "+919000000000",
                "pre_cta_url": "https://example.com/guard",
                "post_cta_url": "https://example.com/ended",
            }
        )
        self.assertEqual(
            body["settings"],
            {
                "callback_url": "https://example.com/guard",
                "status_callback_url": "https://example.com/ended",
                "cta": {"phone_number": "+919000000000"},
            },
        )


class TestIvrsOptionsForwardsWebhookUrl(unittest.TestCase):
    """The option level pre-CTA guard lands on `webhook_url`.

    Unlike the menu level hooks, this one also reaches an IVR that already
    exists, because `ivrs_options_create` patches an option it finds.
    """

    # pylint: disable=no-self-use
    def _captured(
        self,
        args: Dict[str, Any],
        existing_input: str,
    ) -> Dict[str, Any]:
        listed = mock.Mock()
        listed.status_code = 200
        listed.parsed.results = [mock.Mock(id=99, input_=existing_input)]
        with mock.patch(
            "jaxl.api.resources.ivrs.jaxl_api_client", return_value=mock.Mock()
        ), mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_options_list"
        ) as options_list, mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_options_create"
        ) as create_endpoint, mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_options_partial_update"
        ) as patch_endpoint:
            options_list.sync_detailed.return_value = listed
            ivrs_options_create(args)
        endpoint = (
            patch_endpoint if patch_endpoint.sync_detailed.called else create_endpoint
        )
        return {
            "patched": patch_endpoint.sync_detailed.called,
            "body": dict(
                endpoint.sync_detailed.call_args.kwargs["json_body"].to_dict()
            ),
        }

    def _args(self, **extra: Any) -> Dict[str, Any]:
        return {
            "ivr": 7,
            "input_": "1",
            "message": "Sales",
            "phone": "+919000000000",
            **extra,
        }

    def test_guard_reaches_a_brand_new_option(self) -> None:
        captured = self._captured(
            self._args(pre_cta_url="https://example.com/opt-guard"),
            existing_input="9",
        )
        self.assertFalse(captured["patched"])
        self.assertEqual(
            captured["body"]["webhook_url"], "https://example.com/opt-guard"
        )

    def test_guard_reaches_an_option_that_already_exists(self) -> None:
        captured = self._captured(
            self._args(pre_cta_url="https://example.com/opt-guard"),
            existing_input="1",
        )
        self.assertTrue(captured["patched"])
        self.assertEqual(
            captured["body"]["webhook_url"], "https://example.com/opt-guard"
        )

    def test_without_the_flag_a_patch_leaves_the_url_alone(self) -> None:
        """Omitting the key preserves it; sending null would clear it."""
        captured = self._captured(self._args(), existing_input="1")
        self.assertTrue(captured["patched"])
        self.assertNotIn("webhook_url", captured["body"])


if __name__ == "__main__":
    unittest.main()


class TestIvrsUpdateMerges(unittest.TestCase):
    """A request carries every setting, so `ivrs_update` reads them back first.

    Sending only the flags given would reset the rest to their defaults.
    """

    # pylint: disable=no-self-use
    def _existing(self, name: str, settings: Optional[Dict[str, Any]]) -> mock.Mock:
        """An IVR as the API hands it back; None for one with no settings."""
        menu = mock.Mock()
        # `name` is a keyword of Mock itself, so it is assigned afterwards.
        menu.name = name
        menu.hangup = False
        menu.settings = (
            UNSET if settings is None else mock.Mock(additional_properties=settings)
        )
        return menu

    def _captured_body(
        self, args: Dict[str, Any], existing: mock.Mock
    ) -> Dict[str, Any]:
        with mock.patch(
            "jaxl.api.resources.ivrs.jaxl_api_client", return_value=mock.Mock()
        ), mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_retrieve"
        ) as retrieve, mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_partial_update"
        ) as endpoint:
            retrieve.sync_detailed.return_value = mock.Mock(parsed=existing)
            ivrs_update(args)
        json_body = endpoint.sync_detailed.call_args.kwargs["json_body"]
        return dict(json_body.to_dict())

    def test_settings_left_out_are_kept(self) -> None:
        body = self._captured_body(
            {"ivr": 7, "post_cta_url": "https://example.com/ended"},
            self._existing(
                "Support",
                {
                    "callback_url": "https://example.com/guard",
                    "cta": {"phone_number": "+919000000000"},
                },
            ),
        )
        self.assertEqual(
            body["settings"],
            {
                "callback_url": "https://example.com/guard",
                "cta": {"phone_number": "+919000000000"},
                "status_callback_url": "https://example.com/ended",
            },
        )

    def test_a_named_setting_is_replaced(self) -> None:
        body = self._captured_body(
            {"ivr": 7, "pre_cta_url": "https://example.com/new"},
            self._existing(
                "Support",
                {
                    "callback_url": "https://example.com/old",
                    "cta": {"phone_number": "+919000000000"},
                },
            ),
        )
        self.assertEqual(body["settings"]["callback_url"], "https://example.com/new")

    def test_the_name_is_read_back_when_not_renamed(self) -> None:
        """The API wants a name on every update, so the current one is sent."""
        body = self._captured_body(
            {"ivr": 7, "post_cta_url": "https://example.com/ended"},
            self._existing("Support", None),
        )
        self.assertEqual(body["name"], "Support")

    def test_message_renames(self) -> None:
        body = self._captured_body(
            {"ivr": 7, "message": "Sales"},
            self._existing("Support", None),
        )
        self.assertEqual(body["name"], "Sales")

    def test_no_flags_leaves_the_settings_alone(self) -> None:
        """UNSET keeps `settings` out, so the IVR keeps what it has."""
        body = self._captured_body({"ivr": 7}, self._existing("Support", None))
        self.assertNotIn("settings", body)

    def test_pre_cta_is_allowed_when_the_ivr_already_has_a_cta(self) -> None:
        """The CTA it guards is already there, so no CTA flag is needed."""
        body = self._captured_body(
            {"ivr": 7, "pre_cta_url": "https://example.com/guard"},
            self._existing("Support", {"cta": {"phone_number": "+919000000000"}}),
        )
        self.assertEqual(body["settings"]["callback_url"], "https://example.com/guard")

    def test_pre_cta_is_refused_when_the_ivr_has_no_cta(self) -> None:
        with mock.patch(
            "jaxl.api.resources.ivrs.jaxl_api_client", return_value=mock.Mock()
        ), mock.patch("jaxl.api.resources.ivrs.v1_ivr_retrieve") as retrieve:
            retrieve.sync_detailed.return_value = mock.Mock(
                parsed=self._existing("Support", None)
            )
            with self.assertRaises(ValueError):
                ivrs_update({"ivr": 7, "pre_cta_url": "https://example.com/guard"})

    def test_a_failed_read_is_returned_without_updating(self) -> None:
        """Nothing is known to merge onto, so no update is attempted."""
        with mock.patch(
            "jaxl.api.resources.ivrs.jaxl_api_client", return_value=mock.Mock()
        ), mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_retrieve"
        ) as retrieve, mock.patch(
            "jaxl.api.resources.ivrs.v1_ivr_partial_update"
        ) as endpoint:
            failed = mock.Mock(parsed=None)
            retrieve.sync_detailed.return_value = failed
            self.assertIs(ivrs_update({"ivr": 7}), failed)
        endpoint.sync_detailed.assert_not_called()
