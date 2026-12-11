"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Type, TypeVar

import attr

from ..models.org_member_role_enum import OrgMemberRoleEnum

T = TypeVar("T", bound="AppHandoffResponse")


@attr.s(auto_attribs=True)
class AppHandoffResponse:
    """The ticket, plus what was provisioned to make it.

    `ticket` is the whole point: it is what travels to the browser, it dies in
    seconds and it works once. It is deliberately NOT a context -- a context
    carries credentials, and this response is one hop away from a browser.

    `organization_id` and `member_id` are here because this call **creates**
    things. A provisioning endpoint that returns only an opaque string leaves
    its caller unable to log, reconcile or support what it just made. Both are
    safe to return: the channel is server-to-server, and the caller is the
    credential that owns the App these ids live under.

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
            member_id (int): AppUser id resolved or created for org_member_email. <br/>To find this member in the
                organization's employee list, match it against that payload's <b>app_user_id</b> -- not its <b>id</b>, which is
                the employment row and a different number.
            org_member_role (OrgMemberRoleEnum):
    """

    ticket: str
    organization_id: int
    member_id: int
    org_member_role: OrgMemberRoleEnum
    additional_properties: Dict[str, Any] = attr.ib(init=False, factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        ticket = self.ticket
        organization_id = self.organization_id
        member_id = self.member_id
        org_member_role = self.org_member_role.value

        field_dict: Dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ticket": ticket,
                "organization_id": organization_id,
                "member_id": member_id,
                "org_member_role": org_member_role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: Type[T], src_dict: Dict[str, Any]) -> T:
        d = src_dict.copy()
        ticket = d.pop("ticket")

        organization_id = d.pop("organization_id")

        member_id = d.pop("member_id")

        org_member_role = OrgMemberRoleEnum(d.pop("org_member_role"))

        app_handoff_response = cls(
            ticket=ticket,
            organization_id=organization_id,
            member_id=member_id,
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
