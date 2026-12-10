"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import argparse
from typing import Any, Dict

from jaxl.api._client import JaxlApiModule, jaxl_api_client
from jaxl.api.client.api.v1 import v1_apps_handoff_create
from jaxl.api.client.models.app_handoff_request_request import (
    AppHandoffRequestRequest,
)
from jaxl.api.client.models.app_handoff_response import AppHandoffResponse
from jaxl.api.client.models.org_member_role_enum import OrgMemberRoleEnum
from jaxl.api.client.types import Response


def _require_lowercase(email: str) -> str:

    if email != email.lower():
        raise ValueError(f"email must be lowercase, got {email!r}")
    return email


def handoffs_create(args: Dict[str, Any]) -> Response[AppHandoffResponse]:
    """Mint a one-shot handoff ticket for one (organization, member).

    Call ONE of two. A partner's SERVER gets a `ticket` here; its BROWSER
    redeems that ticket at `/v1/apps/context/` for the real credentials, so
    no credential ever crosses the server-to-browser hop.

    * The ticket lives ~30 seconds and works once. Mint it immediately
      before rendering the page that carries it, never before a redirect.
    * It needs a server-side (CLI) credential; a WEB one is refused 403, so
      a script on the partner's page cannot mint tickets of its own.
      `JaxlApiClient` always presents platform 3, so the credentials file
      satisfies this, not anything done here.
    * Both emails must already be lowercase -- see `_require_lowercase`.
    * `org_member_role` is required; omitted or null answers 400. `MEMBER`
      is the ordinary agent and `PAYMENT` is the org manager (more than
      `TEAM` and `IVR` together, despite the name). The owner is not a role:
      repeat the owner's own address as `member_email`, with `MEMBER`. Read
      the values off `OrgMemberRoleEnum` -- the server's allowlist has grown
      once already.
    * The role is settled on a member's FIRST handoff; every later one is a
      login and changes nothing. A different role for a member who already
      exists is a 400 naming the role they hold -- this endpoint cannot
      promote or demote anybody. So show `org_member_role` off the
      response, never your own form value: they agree only on a 200. That
      400 is absent from the schema, so it is not modelled: `parsed` is
      `None` and the reason is in `content`, read behind `status_code`.
    * A 403 is uniform by design: "not yours", "member removed" and "wrong
      credential type" read alike so the endpoint cannot be used to probe
      who exists. So the response is returned as-is, nothing interpreted.
    """
    # Required on the wire, so a missing role is a caller bug rather than a
    # shorthand for "plain member", and the KeyError says so here.
    role = OrgMemberRoleEnum(args["role"])
    # Before the client is built, not inside `json_body`: Python evaluates
    # `client=` first, and `jaxl_api_client` attests the device and signs an
    # api token -- all of it wasted on a capital letter visible from here.
    owner_email = _require_lowercase(args["owner_email"])
    member_email = _require_lowercase(args["member_email"])
    return v1_apps_handoff_create.sync_detailed(
        client=jaxl_api_client(
            JaxlApiModule.ACCOUNT,
            credentials=args.get("credentials", None),
            # `owner_email` names the organization, so there is none to
            # preset -- and the default spends a `first_org_id()` round-trip
            # fetching one we never send.
            set_org_id=False,
            # This endpoint's `security` asks for the App credential only, and
            # the view reads `request.auth`, never `request.user`. Requiring a
            # user's auth token would make an integrator's server keep one it
            # has no use for.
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
        # The same check the function applies, so the CLI and an SDK caller
        # cannot disagree about what a valid address is.
        type=_require_lowercase,
        help="Email of the organization's owner. "
        + "Identifies the organization; one owner is one organization.",
    )
    create_parser.add_argument(
        "--member-email",
        required=True,
        type=_require_lowercase,
        help="Email of the member to hand over. "
        + "Pass the owner's own address here to hand over the owner.",
    )
    create_parser.add_argument(
        "--role",
        required=True,
        # Off the generated enum, never hand-written: the server's allowlist
        # has grown once (PAYMENT) and will again, and a list typed out here
        # would go stale in silence.
        choices=[role.value for role in OrgMemberRoleEnum],
        help="MEMBER is the ordinary agent. PAYMENT is the org manager. "
        + "For the owner, send MEMBER and repeat the owner's address above.",
    )
    create_parser.set_defaults(
        func=handoffs_create,
        _arg_keys=["owner_email", "member_email", "role"],
    )


class JaxlHandoffsSDK:
    # pylint: disable=no-self-use
    def create(self, **kwargs: Any) -> Response[AppHandoffResponse]:
        return handoffs_create(kwargs)
