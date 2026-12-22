"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import argparse
from typing import Any, Dict, Optional, Union, cast

from jaxl.api._client import JaxlApiModule, jaxl_api_client
from jaxl.api.client.api.v1 import (
    v1_ivr_create,
    v1_ivr_list,
    v1_ivr_options_create,
    v1_ivr_options_list,
    v1_ivr_options_partial_update,
    v1_ivr_partial_update,
    v1_ivr_retrieve,
)
from jaxl.api.client.models.cta_request import CTARequest
from jaxl.api.client.models.id_enum import IdEnum
from jaxl.api.client.models.ivr_collection_request import IVRCollectionRequest
from jaxl.api.client.models.ivr_menu_request import IVRMenuRequest
from jaxl.api.client.models.ivr_menu_request_settings import (
    IVRMenuRequestSettings,
)
from jaxl.api.client.models.ivr_menu_response import IVRMenuResponse
from jaxl.api.client.models.ivr_options_invalid_response import (
    IVROptionsInvalidResponse,
)
from jaxl.api.client.models.ivr_options_request import IVROptionsRequest
from jaxl.api.client.models.ivr_options_response import IVROptionsResponse
from jaxl.api.client.models.next_or_cta_request import NextOrCTARequest
from jaxl.api.client.models.paginated_ivr_menu_response_list import (
    PaginatedIVRMenuResponseList,
)
from jaxl.api.client.models.patched_ivr_menu_request import (
    PatchedIVRMenuRequest,
)
from jaxl.api.client.models.patched_ivr_menu_request_settings import (
    PatchedIVRMenuRequestSettings,
)
from jaxl.api.client.models.patched_ivr_options_update_request import (
    PatchedIVROptionsUpdateRequest,
)
from jaxl.api.client.models.v1_ivr_list_duration import V1IvrListDuration
from jaxl.api.client.types import UNSET, Response, Unset
from jaxl.api.resources._constants import DEFAULT_LIST_LIMIT


def ivrs_list(args: Dict[str, Any]) -> Response[PaginatedIVRMenuResponseList]:
    return v1_ivr_list.sync_detailed(
        client=jaxl_api_client(
            JaxlApiModule.CALL,
            credentials=args.get("credentials", None),
            auth_token=args.get("auth_token", None),
        ),
        assigned=args.get("assigned", False),
        duration=V1IvrListDuration.ONE_WEEK,
        limit=args.get("limit", DEFAULT_LIST_LIMIT),
        offset=args.get("offset", None),
    )


# Flag name to IVR setting name.
PRE_POST_CTA_SETTINGS = {
    "pre_cta_url": "callback_url",
    "pre_cta_method": "callback_url_method",
    "post_cta_url": "status_callback_url",
    "post_cta_method": "status_callback_url_method",
}


def _menu_cta(args: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """CTA to execute as soon as the caller enters the IVR, if any."""
    cta = CTARequest(
        phone_number=args.get("phone") or UNSET,
        devices=args.get("devices") or UNSET,
        appusers=args.get("appusers") or UNSET,
        collections=(
            IVRCollectionRequest(
                type=IdEnum.VALUE_2,
                collection_ids=args["teams"],
            )
            if args.get("teams")
            else UNSET
        ),
        webhook=args.get("webhook") or UNSET,
    )
    return cta.to_dict() or None


def _menu_settings(
    args: Dict[str, Any],
    current: Optional[Dict[str, Any]] = None,
) -> Union[Unset, Dict[str, Any]]:
    """IVR settings for the immediate CTA, or UNSET when none were asked for.

    Merges onto `current`, so a flag left out keeps the value it has.
    """
    merged: Dict[str, Any] = dict(current or {})
    asked = False
    for arg_key, settings_key in PRE_POST_CTA_SETTINGS.items():
        value = args.get(arg_key, None)
        if value is not None:
            merged[settings_key] = value
            asked = True
    cta = _menu_cta(args)
    if cta is not None:
        merged["cta"] = cta
        asked = True
    if args.get("no_speak_greeting"):
        merged["speak_greeting"] = False
        asked = True
    if args.get("ask_for_input") is not None:
        merged["ask_for_input"] = args["ask_for_input"]
        asked = True
    if args.get("confirm_input"):
        merged["confirm_input"] = True
        asked = True
    if not asked:
        return UNSET
    if merged.get("confirm_input") and merged.get("ask_for_input") is None:
        raise ValueError("--confirm-input requires --ask-for-input")
    if (
        merged.get("callback_url_method") is not None
        and merged.get("callback_url") is None
    ):
        raise ValueError("--pre-cta-method requires --pre-cta-url")
    if (
        merged.get("status_callback_url_method") is not None
        and merged.get("status_callback_url") is None
    ):
        raise ValueError("--post-cta-method requires --post-cta-url")
    if merged.get("cta") is None:
        if merged.get("callback_url") is not None:
            raise ValueError(
                "--pre-cta-url guards a CTA, so it needs one of "
                "--phone, --devices, --appusers, --teams or --webhook"
            )
        if merged.get("ask_for_input") is not None:
            raise ValueError(
                "--ask-for-input collects data for a CTA, so it needs one of "
                "--phone, --devices, --appusers, --teams or --webhook"
            )
        if merged.get("speak_greeting") is False:
            raise ValueError(
                "--no-speak-greeting orders the greeting against a CTA, so it "
                "needs one of --phone, --devices, --appusers, --teams or --webhook"
            )
    return merged


def ivrs_create(args: Dict[str, Any]) -> Response[IVRMenuResponse]:
    settings = _menu_settings(args)
    return v1_ivr_create.sync_detailed(
        client=jaxl_api_client(
            JaxlApiModule.CALL,
            credentials=args.get("credentials", None),
            auth_token=args.get("auth_token", None),
        ),
        json_body=IVRMenuRequest(
            name=args["message"],
            hangup=args.get("hangup", False),
            settings=(
                UNSET
                if isinstance(settings, Unset)
                else IVRMenuRequestSettings.from_dict(settings)
            ),
        ),
    )


def ivrs_update(args: Dict[str, Any]) -> Response[Union[Any, IVRMenuResponse]]:
    """Update an existing IVR.

    Current settings are read back and merged with the flags given.
    """
    client = jaxl_api_client(
        JaxlApiModule.CALL,
        credentials=args.get("credentials", None),
        auth_token=args.get("auth_token", None),
    )
    existing = v1_ivr_retrieve.sync_detailed(args["ivr"], client=client)
    menu = existing.parsed
    if menu is None:
        return cast(Response[Union[Any, IVRMenuResponse]], existing)
    current = (
        dict(menu.settings.additional_properties)
        if not isinstance(menu.settings, Unset)
        else {}
    )
    settings = _menu_settings(args, current=current)
    return v1_ivr_partial_update.sync_detailed(
        args["ivr"],
        client=client,
        json_body=PatchedIVRMenuRequest(
            name=args.get("message") or menu.name,
            hangup=menu.hangup,
            settings=(
                UNSET
                if isinstance(settings, Unset)
                else PatchedIVRMenuRequestSettings.from_dict(settings)
            ),
        ),
    )


def create_next_or_cta(args: Dict[str, Any]) -> NextOrCTARequest:
    return (
        NextOrCTARequest(next_=args["next_"], cta=None)
        if args.get("next_", None) is not None
        else NextOrCTARequest(
            next_=None,
            cta=CTARequest(
                phone_number=args.get("phone"),
                devices=args.get("devices"),
                appusers=args.get("appusers"),
                collections=(
                    IVRCollectionRequest(
                        type=IdEnum.VALUE_2,
                        collection_ids=args["teams"],
                    )
                    if args.get("teams")
                    else None
                ),
                webhook=args.get("webhook"),
            ),
        )
    )


def ivrs_options_create(
    args: Dict[str, Any],
) -> Response[Union[IVROptionsInvalidResponse, IVROptionsResponse]]:
    client = jaxl_api_client(
        JaxlApiModule.CALL,
        credentials=args.get("credentials", None),
        auth_token=args.get("auth_token", None),
    )
    next_or_cta = create_next_or_cta(args)
    # UNSET, not None, so that omitting the flag leaves an already
    # configured URL untouched instead of clearing it.
    webhook_url = args.get("pre_cta_url") or UNSET

    # Check whether this args["input_"] is already configured for IVR.
    # Accordingly, either patch or create.
    options_response = v1_ivr_options_list.sync_detailed(
        menu_id=args["ivr"],
        client=client,
    )
    if options_response.status_code != 200 or options_response.parsed is None:
        raise ValueError(
            f"Unable to fetch existing options for IVR#{args['ivr']}, please try again"
        )
    existing_option_id = None
    for option in options_response.parsed.results:
        if option.input_ == args["input_"]:
            existing_option_id = option.id
            break

    return (
        v1_ivr_options_partial_update.sync_detailed(
            id=existing_option_id,
            menu_id=args["ivr"],
            client=client,
            json_body=PatchedIVROptionsUpdateRequest(
                name=args["message"],
                enabled=args.get("enabled", True),
                next_or_cta=next_or_cta,
                webhook_url=webhook_url,
                # When needs_data_prompt is enabled, we need a message to speak out
                needs_data_prompt=None,
                # When needs_data_prompt is enabled, enabling confirmation will speak back the
                # input to the user for double confirmation
                confirmation=None,
            ),
        )
        if existing_option_id is not None
        else v1_ivr_options_create.sync_detailed(
            menu_id=args["ivr"],
            client=client,
            json_body=IVROptionsRequest(
                name=args["message"],
                input_=args["input_"],
                next_or_cta=next_or_cta,
                enabled=args.get("enabled", True),
                webhook_url=webhook_url,
                # When needs_data_prompt is enabled, we need a message to speak out
                needs_data_prompt=None,
                # When needs_data_prompt is enabled, enabling confirmation will speak back the
                # input to the user for double confirmation
                confirmation=None,
            ),
        )
    )


IVR_CTA_KEYS = [
    "next_",
    "phone",
    "devices",
    "appusers",
    "teams",
    "webhook",
]

IVR_INPUTS = (
    "0",
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "*",
    "#",
)


def add_next_or_cta_flags(
    parser: argparse.ArgumentParser,
) -> argparse._MutuallyExclusiveGroup:
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--phone", type=str, help="Send to a phone number")
    group.add_argument("--devices", type=int, nargs="+", help="Send to devices")
    group.add_argument("--appusers", type=int, nargs="+", help="Send to app users")
    group.add_argument("--teams", type=int, nargs="+", help="Send to teams")
    group.add_argument("--webhook", type=str, help="Send to a webhook URL")
    group.add_argument("--next", type=int, dest="next_", help="Next IVR ID")
    return group


# `next` is an option CTA only, so it is absent here.
MENU_CTA_KEYS = [
    "phone",
    "devices",
    "appusers",
    "teams",
    "webhook",
]


def add_menu_cta_flags(
    parser: argparse.ArgumentParser,
) -> argparse._ArgumentGroup:
    """Immediate CTA flags.  Optional, unlike the option CTA group."""
    section = parser.add_argument_group(
        "immediate CTA",
        "Runs as the caller enters. Pick at most one. IDs come from "
        "`jaxl teams|members|devices list`.",
    )
    group = section.add_mutually_exclusive_group(required=False)
    group.add_argument("--phone", type=str, help="Transfer to a phone number")
    group.add_argument("--devices", type=int, nargs="+", help="Ring devices, by ID")
    group.add_argument("--appusers", type=int, nargs="+", help="Ring app users, by ID")
    group.add_argument("--teams", type=int, nargs="+", help="Ring teams, by ID")
    group.add_argument("--webhook", type=str, help="Hand the call to a webhook URL")
    section.add_argument(
        "--no-speak-greeting",
        action="store_true",
        help="Skip the greeting and run the CTA straight away",
    )
    return section


MENU_SETTINGS_KEYS = [
    "pre_cta_url",
    "pre_cta_method",
    "post_cta_url",
    "post_cta_method",
    "ask_for_input",
    "confirm_input",
]


def add_menu_settings_flags(parser: argparse.ArgumentParser) -> None:
    """The webhooks and caller input that surround an immediate CTA."""

    pre_cta = parser.add_argument_group(
        "pre-CTA settings",
        "Run before the CTA. Each needs a CTA flag above.",
    )
    pre_cta.add_argument(
        "--ask-for-input",
        required=False,
        default=None,
        help='Prompt for digits. Jaxl appends ", followed by star sign"',
    )
    pre_cta.add_argument(
        "--confirm-input",
        action="store_true",
        help="Repeat the input back to confirm. Needs --ask-for-input",
    )
    pre_cta.add_argument(
        "--pre-cta-url",
        required=False,
        default=None,
        help="Webhook before the CTA. Proceeds only on 200 OK",
    )
    pre_cta.add_argument(
        "--pre-cta-method",
        required=False,
        default=None,
        choices=["GET", "POST"],
        help="Method for --pre-cta-url. Default: POST",
    )
    status_callback = parser.add_argument_group(
        "status callback (post-CTA)",
        "Fires once the call ends. Needs no CTA.",
    )
    status_callback.add_argument(
        "--post-cta-url",
        required=False,
        default=None,
        help="Webhook invoked with the finished call's metadata",
    )
    status_callback.add_argument(
        "--post-cta-method",
        required=False,
        default=None,
        choices=["GET", "POST"],
        help="Method for --post-cta-url. Default: POST",
    )


def _options_subparser(parser: argparse.ArgumentParser) -> None:
    """Returns ivr options resource subparser."""
    subparsers = parser.add_subparsers(dest="action", required=True)

    options_configure_ivr = subparsers.add_parser(
        "configure",
        help="Configure IVR options",
    )
    options_configure_ivr.add_argument(
        "--ivr",
        required=True,
        type=int,
        help="IVR for which this option needs to be created",
    )
    options_configure_ivr.add_argument(
        "--input",
        dest="input_",
        type=str,
        required=True,
        help="Expected DTMF input from the user",
    )
    options_configure_ivr.add_argument(
        "--message",
        required=True,
        type=str,
        help="Message to speak when referencing this option",
    )
    options_configure_ivr.add_argument(
        "--pre-cta-url",
        required=False,
        default=None,
        help="Pre-CTA guard URL for this option. Invoked before the option's "
        "CTA; the CTA proceeds on 200, anything else hangs up. Unlike the IVR "
        "level --pre-cta-url, this one cannot override the CTA.",
    )
    _group = add_next_or_cta_flags(options_configure_ivr)
    options_configure_ivr.set_defaults(
        func=ivrs_options_create,
        _arg_keys=[
            "input_",
            "ivr",
            "message",
            "pre_cta_url",
        ]
        + IVR_CTA_KEYS,
    )


def _subparser(parser: argparse.ArgumentParser) -> None:
    """Manage IVRs (Interactive Voice Response)"""
    subparsers = parser.add_subparsers(dest="action", required=True)

    # list ivr
    ivrs_list_parser = subparsers.add_parser(
        "list",
        help="List IVRs",
    )
    ivrs_list_parser.add_argument(
        "--assigned",
        action="store_true",
        required=False,
        help="Use this flag to only list IVRs assigned to atleast 1 Phone Number",
    )
    ivrs_list_parser.add_argument(
        "--limit",
        default=DEFAULT_LIST_LIMIT,
        required=False,
        help="List page size",
    )
    ivrs_list_parser.add_argument(
        "--offset",
        default=None,
        required=False,
        help="List page offset",
    )
    ivrs_list_parser.set_defaults(
        func=ivrs_list,
        _arg_keys=["assigned", "limit", "offset"],
    )

    # create ivr
    ivrs_create_parser = subparsers.add_parser(
        "create",
        help="Create a new IVR",
    )
    ivrs_create_parser.add_argument(
        "--message",
        required=True,
        help="Message to speak when user connects to this IVR",
    )
    ivrs_create_parser.add_argument(
        "--hangup",
        action="store_true",
        help="Whether to hangup after speaking out the message. Default: False.",
    )
    add_menu_cta_flags(ivrs_create_parser)
    add_menu_settings_flags(ivrs_create_parser)
    ivrs_create_parser.set_defaults(
        func=ivrs_create,
        _arg_keys=["message", "hangup", "no_speak_greeting"]
        + MENU_SETTINGS_KEYS
        + MENU_CTA_KEYS,
    )

    # update ivr subparser
    ivrs_update_parser = subparsers.add_parser(
        "update",
        help="Update an existing IVR",
    )
    ivrs_update_parser.add_argument(
        "--ivr",
        required=True,
        type=int,
        help="ID of the IVR to update, from `jaxl ivrs list`",
    )
    ivrs_update_parser.add_argument(
        "--message",
        required=False,
        default=None,
        help="Rename the IVR. Left out, it keeps the name it has",
    )
    add_menu_cta_flags(ivrs_update_parser)
    add_menu_settings_flags(ivrs_update_parser)
    ivrs_update_parser.set_defaults(
        func=ivrs_update,
        _arg_keys=["ivr", "message", "no_speak_greeting"]
        + MENU_SETTINGS_KEYS
        + MENU_CTA_KEYS,
    )

    # create ivr options subparser
    _options_subparser(subparsers.add_parser("options", help="Manage IVR Options"))


class JaxlIVROptionsSDK:
    # pylint: disable=no-self-use
    def configure(
        self, **kwargs: Any
    ) -> Response[Union[IVROptionsInvalidResponse, IVROptionsResponse]]:
        return ivrs_options_create(kwargs)


class JaxlIVRsSDK:

    def __init__(self) -> None:
        self.options = JaxlIVROptionsSDK()

    # pylint: disable=no-self-use
    def create(self, **kwargs: Any) -> Response[IVRMenuResponse]:
        return ivrs_create(kwargs)

    # pylint: disable=no-self-use
    def list(self, **kwargs: Any) -> Response[PaginatedIVRMenuResponseList]:
        return ivrs_list(kwargs)
