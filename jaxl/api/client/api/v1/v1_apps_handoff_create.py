"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from http import HTTPStatus
from typing import Any, Dict, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.app_handoff_error import AppHandoffError
from ...models.app_handoff_request_request import AppHandoffRequestRequest
from ...models.app_handoff_response import AppHandoffResponse
from ...types import Response


def _get_kwargs(
    *,
    client: AuthenticatedClient,
    json_body: AppHandoffRequestRequest,
) -> Dict[str, Any]:
    url = "{}/v1/apps/handoff/".format(client.base_url)

    headers: Dict[str, str] = client.get_headers()
    cookies: Dict[str, Any] = client.get_cookies()

    json_json_body = json_body.to_dict()

    return {
        "method": "post",
        "url": url,
        "headers": headers,
        "cookies": cookies,
        "timeout": client.get_timeout(),
        "json": json_json_body,
    }


def _parse_response(
    *, client: Client, response: httpx.Response
) -> Optional[Union[AppHandoffError, AppHandoffResponse]]:
    if response.status_code == HTTPStatus.OK:
        response_200 = AppHandoffResponse.from_dict(response.json())

        return response_200
    if response.status_code == HTTPStatus.BAD_REQUEST:
        response_400 = AppHandoffError.from_dict(response.json())

        return response_400
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(f"Unexpected status code: {response.status_code}")
    else:
        return None


def _build_response(
    *, client: Client, response: httpx.Response
) -> Response[Union[AppHandoffError, AppHandoffResponse]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    json_body: AppHandoffRequestRequest,
) -> Response[Union[AppHandoffError, AppHandoffResponse]]:
    """Provision an integrator's user and hand back a one-shot ticket.

    This is step one of two, and the split is the security property, not
    an API style choice. An integrator's SERVER calls here with two email
    addresses; what it gets back is a **ticket**, not a context. The
    ticket then travels through the integrator's page into a BROWSER,
    which redeems it at `/v1/apps/context/` for the real credentials.

    Why not return the context here and let the server pass it on: the
    context carries an api_token, an org-scoped auth token and a
    transport ticket. Handing that set to a server that must then move it
    into a browser means the credentials exist, in full, in a hop we do
    not control -- a page template, a log line, a referrer header. The
    ticket exists so that the thing crossing that hop is worth nothing
    after a few seconds and nothing at all on second use.

    Everything missing is created on the way: the `User`, the `AppUser`,
    the `Organization` for the owner, and the member's accepted
    employment. `org_member_role` is **required**. (It was optional once;
    the serializer's `required` list is the contract, and drf-spectacular
    publishes it, so this sentence saying otherwise contradicted the same
    schema document it appears in.)

    **An integrator may name roles in its own words**
    (founder-decided, 2026-12-14). By default the field takes Jaxl's own
    role names. An application can instead be configured with its OWN
    role vocabulary, and then those words are the only ones it accepts --
    Jaxl's names stop being accepted for it, so one member can never be
    settled under two spellings of the same role. The translation is
    ours, both ways: the role in the 200, and the role named in a 400,
    come back in the SAME vocabulary the request used. That is why this
    field is a string and not an enum in the schema -- the legal set is a
    property of the application, which one schema document generated for
    every caller cannot express. A 400 on an unrecognised word lists the
    words that application accepts.

    **The role is settled on a member's first handoff and never changed
    by a later one** (founder-decided, 2026-12-10). The first handoff is
    the one that provisions the member, so the role it sends is the role
    they get; every handoff after that is a login. Sending the same role
    again succeeds and changes nothing. Sending a DIFFERENT role is a
    400 -- this endpoint cannot promote or demote anybody, by design, and
    a member who already existed in the organization (through Jaxl's own
    signup or invite) already has a role for this purpose. The response
    carries `org_member_role` so an integrator displays what the member
    IS rather than what its own form collected.

    **That 400 names the role as a field, not only in a sentence.** The
    body is `AppHandoffErrorSerializer`: `org_member_role` holds the role
    the member already has, so recovering is re-sending the request with
    that value rather than parsing English out of `detail`.

    **The organization's OWNER is inside the rule, like every other
    member** (founder-decided, 2026-12-14). The point of settling a role
    is that Jaxl's view of a member and the integrator's view agree, and
    an exemption for the member with the widest permissions is the one
    exemption that undoes it. Send the role the owner holds and the
    handoff succeeds; send a different one and it is a 400, exactly as
    for anybody else.

    Handoff still cannot *set* an owner's role -- the owner is made an
    employee of their own organization at the moment it is created, so no
    handoff is ever the one that provisions them, and only that handoff
    can grant. So their role is always the derived one: the ordinary
    no-extra-permissions role for an organization this endpoint just
    created (`MEMBER`, or whichever of the integrator's own words maps
    onto it), whatever Jaxl's own tooling granted for one that already
    existed. The second shape is the only
    one an integrator cannot predict, and the 400 names the value in its
    `org_member_role` field -- one informed retry, against organizations
    Jaxl created rather than any this endpoint provisions.

    **A new organization may only be created by handing over its own
    owner** (founder-decided, 2026-12-11). If `org_owner_email` has no
    organization yet, `org_member_email` must be the same address --
    otherwise this is a 400 and nothing is written. Without the rule, one
    request could name an owner who has never heard of Jaxl and a
    different member, and create both: a tenant exists, somebody is
    working inside it, and the person it belongs to was never involved.
    Once the organization exists, any member may be handed over.

    A removed member is **refused**, not resurrected. Rejoining somebody
    who was taken out of an organization is a decision for whoever
    removed them, and it must not be reachable by replaying the request
    that first added them.

    Args:
        json_body (AppHandoffRequestRequest): Who an outside integrator is asking us to provision
            and hand over.

            This is the only shape an integrator can fill in: it holds its own users'
            email addresses, not Jaxl ids, and asking it to learn our ids would mean a
            provisioning round-trip before every session.

            **Both addresses are `required`, which is why this class needs no
            `validate()`.** The owner names the organization and the member names the
            person; neither can stand in for the other. Making them required pushes
            that rule into the schema, where the framework enforces it and the
            OpenAPI document states it -- rather than into a hand-written check that
            the document cannot show. The same move retires the old "a role needs the
            emails" rule: here the emails are always present.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppHandoffError, AppHandoffResponse]]
    """

    kwargs = _get_kwargs(
        client=client,
        json_body=json_body,
    )

    response = httpx.request(
        verify=client.verify_ssl,
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
    json_body: AppHandoffRequestRequest,
) -> Optional[Union[AppHandoffError, AppHandoffResponse]]:
    """Provision an integrator's user and hand back a one-shot ticket.

    This is step one of two, and the split is the security property, not
    an API style choice. An integrator's SERVER calls here with two email
    addresses; what it gets back is a **ticket**, not a context. The
    ticket then travels through the integrator's page into a BROWSER,
    which redeems it at `/v1/apps/context/` for the real credentials.

    Why not return the context here and let the server pass it on: the
    context carries an api_token, an org-scoped auth token and a
    transport ticket. Handing that set to a server that must then move it
    into a browser means the credentials exist, in full, in a hop we do
    not control -- a page template, a log line, a referrer header. The
    ticket exists so that the thing crossing that hop is worth nothing
    after a few seconds and nothing at all on second use.

    Everything missing is created on the way: the `User`, the `AppUser`,
    the `Organization` for the owner, and the member's accepted
    employment. `org_member_role` is **required**. (It was optional once;
    the serializer's `required` list is the contract, and drf-spectacular
    publishes it, so this sentence saying otherwise contradicted the same
    schema document it appears in.)

    **An integrator may name roles in its own words**
    (founder-decided, 2026-12-14). By default the field takes Jaxl's own
    role names. An application can instead be configured with its OWN
    role vocabulary, and then those words are the only ones it accepts --
    Jaxl's names stop being accepted for it, so one member can never be
    settled under two spellings of the same role. The translation is
    ours, both ways: the role in the 200, and the role named in a 400,
    come back in the SAME vocabulary the request used. That is why this
    field is a string and not an enum in the schema -- the legal set is a
    property of the application, which one schema document generated for
    every caller cannot express. A 400 on an unrecognised word lists the
    words that application accepts.

    **The role is settled on a member's first handoff and never changed
    by a later one** (founder-decided, 2026-12-10). The first handoff is
    the one that provisions the member, so the role it sends is the role
    they get; every handoff after that is a login. Sending the same role
    again succeeds and changes nothing. Sending a DIFFERENT role is a
    400 -- this endpoint cannot promote or demote anybody, by design, and
    a member who already existed in the organization (through Jaxl's own
    signup or invite) already has a role for this purpose. The response
    carries `org_member_role` so an integrator displays what the member
    IS rather than what its own form collected.

    **That 400 names the role as a field, not only in a sentence.** The
    body is `AppHandoffErrorSerializer`: `org_member_role` holds the role
    the member already has, so recovering is re-sending the request with
    that value rather than parsing English out of `detail`.

    **The organization's OWNER is inside the rule, like every other
    member** (founder-decided, 2026-12-14). The point of settling a role
    is that Jaxl's view of a member and the integrator's view agree, and
    an exemption for the member with the widest permissions is the one
    exemption that undoes it. Send the role the owner holds and the
    handoff succeeds; send a different one and it is a 400, exactly as
    for anybody else.

    Handoff still cannot *set* an owner's role -- the owner is made an
    employee of their own organization at the moment it is created, so no
    handoff is ever the one that provisions them, and only that handoff
    can grant. So their role is always the derived one: the ordinary
    no-extra-permissions role for an organization this endpoint just
    created (`MEMBER`, or whichever of the integrator's own words maps
    onto it), whatever Jaxl's own tooling granted for one that already
    existed. The second shape is the only
    one an integrator cannot predict, and the 400 names the value in its
    `org_member_role` field -- one informed retry, against organizations
    Jaxl created rather than any this endpoint provisions.

    **A new organization may only be created by handing over its own
    owner** (founder-decided, 2026-12-11). If `org_owner_email` has no
    organization yet, `org_member_email` must be the same address --
    otherwise this is a 400 and nothing is written. Without the rule, one
    request could name an owner who has never heard of Jaxl and a
    different member, and create both: a tenant exists, somebody is
    working inside it, and the person it belongs to was never involved.
    Once the organization exists, any member may be handed over.

    A removed member is **refused**, not resurrected. Rejoining somebody
    who was taken out of an organization is a decision for whoever
    removed them, and it must not be reachable by replaying the request
    that first added them.

    Args:
        json_body (AppHandoffRequestRequest): Who an outside integrator is asking us to provision
            and hand over.

            This is the only shape an integrator can fill in: it holds its own users'
            email addresses, not Jaxl ids, and asking it to learn our ids would mean a
            provisioning round-trip before every session.

            **Both addresses are `required`, which is why this class needs no
            `validate()`.** The owner names the organization and the member names the
            person; neither can stand in for the other. Making them required pushes
            that rule into the schema, where the framework enforces it and the
            OpenAPI document states it -- rather than into a hand-written check that
            the document cannot show. The same move retires the old "a role needs the
            emails" rule: here the emails are always present.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppHandoffError, AppHandoffResponse]]
    """

    return sync_detailed(
        client=client,
        json_body=json_body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    json_body: AppHandoffRequestRequest,
) -> Response[Union[AppHandoffError, AppHandoffResponse]]:
    """Provision an integrator's user and hand back a one-shot ticket.

    This is step one of two, and the split is the security property, not
    an API style choice. An integrator's SERVER calls here with two email
    addresses; what it gets back is a **ticket**, not a context. The
    ticket then travels through the integrator's page into a BROWSER,
    which redeems it at `/v1/apps/context/` for the real credentials.

    Why not return the context here and let the server pass it on: the
    context carries an api_token, an org-scoped auth token and a
    transport ticket. Handing that set to a server that must then move it
    into a browser means the credentials exist, in full, in a hop we do
    not control -- a page template, a log line, a referrer header. The
    ticket exists so that the thing crossing that hop is worth nothing
    after a few seconds and nothing at all on second use.

    Everything missing is created on the way: the `User`, the `AppUser`,
    the `Organization` for the owner, and the member's accepted
    employment. `org_member_role` is **required**. (It was optional once;
    the serializer's `required` list is the contract, and drf-spectacular
    publishes it, so this sentence saying otherwise contradicted the same
    schema document it appears in.)

    **An integrator may name roles in its own words**
    (founder-decided, 2026-12-14). By default the field takes Jaxl's own
    role names. An application can instead be configured with its OWN
    role vocabulary, and then those words are the only ones it accepts --
    Jaxl's names stop being accepted for it, so one member can never be
    settled under two spellings of the same role. The translation is
    ours, both ways: the role in the 200, and the role named in a 400,
    come back in the SAME vocabulary the request used. That is why this
    field is a string and not an enum in the schema -- the legal set is a
    property of the application, which one schema document generated for
    every caller cannot express. A 400 on an unrecognised word lists the
    words that application accepts.

    **The role is settled on a member's first handoff and never changed
    by a later one** (founder-decided, 2026-12-10). The first handoff is
    the one that provisions the member, so the role it sends is the role
    they get; every handoff after that is a login. Sending the same role
    again succeeds and changes nothing. Sending a DIFFERENT role is a
    400 -- this endpoint cannot promote or demote anybody, by design, and
    a member who already existed in the organization (through Jaxl's own
    signup or invite) already has a role for this purpose. The response
    carries `org_member_role` so an integrator displays what the member
    IS rather than what its own form collected.

    **That 400 names the role as a field, not only in a sentence.** The
    body is `AppHandoffErrorSerializer`: `org_member_role` holds the role
    the member already has, so recovering is re-sending the request with
    that value rather than parsing English out of `detail`.

    **The organization's OWNER is inside the rule, like every other
    member** (founder-decided, 2026-12-14). The point of settling a role
    is that Jaxl's view of a member and the integrator's view agree, and
    an exemption for the member with the widest permissions is the one
    exemption that undoes it. Send the role the owner holds and the
    handoff succeeds; send a different one and it is a 400, exactly as
    for anybody else.

    Handoff still cannot *set* an owner's role -- the owner is made an
    employee of their own organization at the moment it is created, so no
    handoff is ever the one that provisions them, and only that handoff
    can grant. So their role is always the derived one: the ordinary
    no-extra-permissions role for an organization this endpoint just
    created (`MEMBER`, or whichever of the integrator's own words maps
    onto it), whatever Jaxl's own tooling granted for one that already
    existed. The second shape is the only
    one an integrator cannot predict, and the 400 names the value in its
    `org_member_role` field -- one informed retry, against organizations
    Jaxl created rather than any this endpoint provisions.

    **A new organization may only be created by handing over its own
    owner** (founder-decided, 2026-12-11). If `org_owner_email` has no
    organization yet, `org_member_email` must be the same address --
    otherwise this is a 400 and nothing is written. Without the rule, one
    request could name an owner who has never heard of Jaxl and a
    different member, and create both: a tenant exists, somebody is
    working inside it, and the person it belongs to was never involved.
    Once the organization exists, any member may be handed over.

    A removed member is **refused**, not resurrected. Rejoining somebody
    who was taken out of an organization is a decision for whoever
    removed them, and it must not be reachable by replaying the request
    that first added them.

    Args:
        json_body (AppHandoffRequestRequest): Who an outside integrator is asking us to provision
            and hand over.

            This is the only shape an integrator can fill in: it holds its own users'
            email addresses, not Jaxl ids, and asking it to learn our ids would mean a
            provisioning round-trip before every session.

            **Both addresses are `required`, which is why this class needs no
            `validate()`.** The owner names the organization and the member names the
            person; neither can stand in for the other. Making them required pushes
            that rule into the schema, where the framework enforces it and the
            OpenAPI document states it -- rather than into a hand-written check that
            the document cannot show. The same move retires the old "a role needs the
            emails" rule: here the emails are always present.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppHandoffError, AppHandoffResponse]]
    """

    kwargs = _get_kwargs(
        client=client,
        json_body=json_body,
    )

    async with httpx.AsyncClient(verify=client.verify_ssl) as _client:
        response = await _client.request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    json_body: AppHandoffRequestRequest,
) -> Optional[Union[AppHandoffError, AppHandoffResponse]]:
    """Provision an integrator's user and hand back a one-shot ticket.

    This is step one of two, and the split is the security property, not
    an API style choice. An integrator's SERVER calls here with two email
    addresses; what it gets back is a **ticket**, not a context. The
    ticket then travels through the integrator's page into a BROWSER,
    which redeems it at `/v1/apps/context/` for the real credentials.

    Why not return the context here and let the server pass it on: the
    context carries an api_token, an org-scoped auth token and a
    transport ticket. Handing that set to a server that must then move it
    into a browser means the credentials exist, in full, in a hop we do
    not control -- a page template, a log line, a referrer header. The
    ticket exists so that the thing crossing that hop is worth nothing
    after a few seconds and nothing at all on second use.

    Everything missing is created on the way: the `User`, the `AppUser`,
    the `Organization` for the owner, and the member's accepted
    employment. `org_member_role` is **required**. (It was optional once;
    the serializer's `required` list is the contract, and drf-spectacular
    publishes it, so this sentence saying otherwise contradicted the same
    schema document it appears in.)

    **An integrator may name roles in its own words**
    (founder-decided, 2026-12-14). By default the field takes Jaxl's own
    role names. An application can instead be configured with its OWN
    role vocabulary, and then those words are the only ones it accepts --
    Jaxl's names stop being accepted for it, so one member can never be
    settled under two spellings of the same role. The translation is
    ours, both ways: the role in the 200, and the role named in a 400,
    come back in the SAME vocabulary the request used. That is why this
    field is a string and not an enum in the schema -- the legal set is a
    property of the application, which one schema document generated for
    every caller cannot express. A 400 on an unrecognised word lists the
    words that application accepts.

    **The role is settled on a member's first handoff and never changed
    by a later one** (founder-decided, 2026-12-10). The first handoff is
    the one that provisions the member, so the role it sends is the role
    they get; every handoff after that is a login. Sending the same role
    again succeeds and changes nothing. Sending a DIFFERENT role is a
    400 -- this endpoint cannot promote or demote anybody, by design, and
    a member who already existed in the organization (through Jaxl's own
    signup or invite) already has a role for this purpose. The response
    carries `org_member_role` so an integrator displays what the member
    IS rather than what its own form collected.

    **That 400 names the role as a field, not only in a sentence.** The
    body is `AppHandoffErrorSerializer`: `org_member_role` holds the role
    the member already has, so recovering is re-sending the request with
    that value rather than parsing English out of `detail`.

    **The organization's OWNER is inside the rule, like every other
    member** (founder-decided, 2026-12-14). The point of settling a role
    is that Jaxl's view of a member and the integrator's view agree, and
    an exemption for the member with the widest permissions is the one
    exemption that undoes it. Send the role the owner holds and the
    handoff succeeds; send a different one and it is a 400, exactly as
    for anybody else.

    Handoff still cannot *set* an owner's role -- the owner is made an
    employee of their own organization at the moment it is created, so no
    handoff is ever the one that provisions them, and only that handoff
    can grant. So their role is always the derived one: the ordinary
    no-extra-permissions role for an organization this endpoint just
    created (`MEMBER`, or whichever of the integrator's own words maps
    onto it), whatever Jaxl's own tooling granted for one that already
    existed. The second shape is the only
    one an integrator cannot predict, and the 400 names the value in its
    `org_member_role` field -- one informed retry, against organizations
    Jaxl created rather than any this endpoint provisions.

    **A new organization may only be created by handing over its own
    owner** (founder-decided, 2026-12-11). If `org_owner_email` has no
    organization yet, `org_member_email` must be the same address --
    otherwise this is a 400 and nothing is written. Without the rule, one
    request could name an owner who has never heard of Jaxl and a
    different member, and create both: a tenant exists, somebody is
    working inside it, and the person it belongs to was never involved.
    Once the organization exists, any member may be handed over.

    A removed member is **refused**, not resurrected. Rejoining somebody
    who was taken out of an organization is a decision for whoever
    removed them, and it must not be reachable by replaying the request
    that first added them.

    Args:
        json_body (AppHandoffRequestRequest): Who an outside integrator is asking us to provision
            and hand over.

            This is the only shape an integrator can fill in: it holds its own users'
            email addresses, not Jaxl ids, and asking it to learn our ids would mean a
            provisioning round-trip before every session.

            **Both addresses are `required`, which is why this class needs no
            `validate()`.** The owner names the organization and the member names the
            person; neither can stand in for the other. Making them required pushes
            that rule into the schema, where the framework enforces it and the
            OpenAPI document states it -- rather than into a hand-written check that
            the document cannot show. The same move retires the old "a role needs the
            emails" rule: here the emails are always present.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppHandoffError, AppHandoffResponse]]
    """

    return (
        await asyncio_detailed(
            client=client,
            json_body=json_body,
        )
    ).parsed
