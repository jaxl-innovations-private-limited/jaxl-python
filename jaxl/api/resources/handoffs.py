"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import argparse
from typing import Any, Dict, Union

from jaxl.api._client import JaxlApiModule, jaxl_api_client
from jaxl.api.client.api.v1 import v1_apps_handoff_create
from jaxl.api.client.models.app_handoff_error import AppHandoffError
from jaxl.api.client.models.app_handoff_request_request import (
    AppHandoffRequestRequest,
)
from jaxl.api.client.models.app_handoff_response import AppHandoffResponse
from jaxl.api.client.models.org_member_role_enum import OrgMemberRoleEnum
from jaxl.api.client.types import Response


def _require_email(email: str) -> str:
    """Lowercase, because mixed case hashes to a second user.

    The shape is checked here because the server answers a malformed
    address with DRF's own `{field: [...]}` body, which this client cannot
    parse: `AppHandoffError` requires `detail`, so it raises instead of
    reporting what went wrong.
    """
    if email != email.lower():
        raise ValueError(f"email must be lowercase, got {email!r}")
    local, _, domain = email.partition("@")
    if not local or "." not in domain or "@" in domain or " " in email:
        raise ValueError(f"not an email address: {email!r}")
    return email


def handoffs_create(
    args: Dict[str, Any],
) -> Response[Union[AppHandoffError, AppHandoffResponse]]:
    """Mint a one-shot handoff ticket for one (organization, member).
    """

    role = OrgMemberRoleEnum(args["role"])
    owner_email = _require_email(args["owner_email"])
    member_email = _require_email(args["member_email"])
    return v1_apps_handoff_create.sync_detailed(
        client=jaxl_api_client(
            JaxlApiModule.ACCOUNT,
            credentials=args.get("credentials", None),
            set_org_id=False,
            require_auth_token=False,
        ),
        json_body=AppHandoffRequestRequest(
            org_owner_email=owner_email,
            org_member_email=member_email,
            org_member_role=role,
        ),
    )


def _subparser(parser: argparse.ArgumentParser) -> None:
    """Hand a partner's own user over to a Jaxl session"""
    subparsers = parser.add_subparsers(dest="action", required=True)

    # create
    create_parser = subparsers.add_parser(
        "create",
        help="Mint a one-shot handoff ticket for one (organization, member)",
    )
    create_parser.add_argument(
        "--owner-email",
        required=True,
        type=_require_email,
        help="Email of the organization's owner. "
        + "Identifies the organization; one owner is one organization.",
    )
    create_parser.add_argument(
        "--member-email",
        required=True,
        type=_require_email,
        help="Email of the member to hand over. "
        + "Must equal --owner-email on the handoff that creates the "
        + "organization: a new tenant is opened by its own owner, so hand the "
        + "owner over first, then any member. Refused 400 otherwise.",
    )
    create_parser.add_argument(
        "--role",
        required=True,
        choices=[role.value for role in OrgMemberRoleEnum],
        help="MEMBER is the ordinary agent. PAYMENT is the org manager, "
        + "refused 400 where the payments app is not installed. "
        + "For the owner, send MEMBER and repeat the owner's address above.",
    )
    create_parser.set_defaults(
        func=handoffs_create,
        _arg_keys=["owner_email", "member_email", "role"],
        # A server mints handoffs, so a refusal must not exit 0. Opted in
        # here, not in the CLI, so no other resource changes.
        _report_failure=True,
    )


class JaxlHandoffsSDK:
    # pylint: disable=no-self-use
    def create(
        self, **kwargs: Any
    ) -> Response[Union[AppHandoffError, AppHandoffResponse]]:
        return handoffs_create(kwargs)
