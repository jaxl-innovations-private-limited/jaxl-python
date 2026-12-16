"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Type, TypeVar

import attr

T = TypeVar("T", bound="AppHandoffResponse")


@attr.s(auto_attribs=True)
class AppHandoffResponse:
    """The ticket, plus what was provisioned to make it.

    `ticket` is the whole point: it is what travels to the browser, it dies in
    seconds and it works once. It is deliberately NOT a context -- a context
    carries credentials, and this response is one hop away from a browser.

    `organization_id` and `org_employee_id` are here because this call
    **creates** things. A provisioning endpoint that returns only an opaque
    string leaves its caller unable to log, reconcile or support what it just
    made. Both are safe to return: the channel is server-to-server, and the
    caller is the credential that owns the App these ids live under.

    **`org_employee_id` replaced an `AppUser` id, and the swap is the point.**
    The first integrator to use this tried to match the old number against
    the employee list and found nothing: that list is keyed on the employment
    row, and we were handing back the identity instead. Two ids for one
    person, with the wrong one returned, is a lookup that fails in a way
    nobody can read. The AppUser id was not lost in the trade -- it arrives
    with the context, as `app.user.app_user_id` -- so this returns the one
    that could not be got any other way.

    **`org_member_role` echoes the request on purpose, and is still worth
    returning.** It is the integrator's only statement from Jaxl about what
    the member IS, and an integrator that renders its own form value instead
    is rendering what it ASKED for. Those two parted company in the first
    version of this endpoint: a second handoff could only ever add permissions
    (`add_role` never removes), so a partner screen could read "member" beside
    somebody Jaxl considered a team administrator. The role is settled on the
    first handoff now, which is what makes an echo true rather than hopeful --
    and the 400 on a mismatch is the other half of the same guarantee.

        Attributes:
            ticket (str): One-shot handoff ticket. <br/>Pass to the browser; the browser sends it to /v1/apps/context/.
                <br/>Valid for seconds and refused on second use.
            organization_id (int): Organization resolved or created for org_owner_email.
            org_employee_id (int): The member's employment in this organization, by id. <br/>This is the <b>id</b> the
                organization's employee list reports -- join on it directly. <br/>It is NOT the AppUser id. That one is a Jaxl-
                internal identity and reaches you anyway, as <b>app.user.app_user_id</b> in the context this ticket buys.
            org_member_role (str): The role the member actually holds, after this call, <b>in the same vocabulary you
                sent</b>. <br/>Always equal to the org_member_role sent, because a role is settled on a member's first handoff
                and never changed by a later one: a handoff that sends a different role is refused with 400 rather than applied.
                <br/><b>No member is exempt, the organization owner included.</b> <br/>Display THIS value, not the one your own
                UI collected -- it is what Jaxl holds, which is the value the two sides have to agree on.
    """

    ticket: str
    organization_id: int
    org_employee_id: int
    org_member_role: str
    additional_properties: Dict[str, Any] = attr.ib(init=False, factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        ticket = self.ticket
        organization_id = self.organization_id
        org_employee_id = self.org_employee_id
        org_member_role = self.org_member_role

        field_dict: Dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ticket": ticket,
                "organization_id": organization_id,
                "org_employee_id": org_employee_id,
                "org_member_role": org_member_role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: Type[T], src_dict: Dict[str, Any]) -> T:
        d = src_dict.copy()
        ticket = d.pop("ticket")

        organization_id = d.pop("organization_id")

        org_employee_id = d.pop("org_employee_id")

        org_member_role = d.pop("org_member_role")

        app_handoff_response = cls(
            ticket=ticket,
            organization_id=organization_id,
            org_employee_id=org_employee_id,
            org_member_role=org_member_role,
        )

        app_handoff_response.additional_properties = d
        return app_handoff_response

    @property
    def additional_keys(self) -> List[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
