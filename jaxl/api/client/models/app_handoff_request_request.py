"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Type, TypeVar

import attr

T = TypeVar("T", bound="AppHandoffRequestRequest")


@attr.s(auto_attribs=True)
class AppHandoffRequestRequest:
    """Who an outside integrator is asking us to provision and hand over.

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

        Attributes:
            org_owner_email (str): Email of the organization's owner. <br/>Identifies the organization; one owner is one
                organization. <br/>The organization is created if the owner has none yet -- but only when org_member_email is
                this same address. See below.
            org_member_email (str): Email of the member this handoff is for. <br/>Created and added to the organization if
                not a member yet. <br/><b>Must equal org_owner_email on the handoff that CREATES the organization.</b> A new
                tenant has to be opened by its own owner, so hand the owner over first; after that, any member. Refused with 400
                otherwise.
            org_member_role (str): The member's role. Required. <br/><b>Which words are legal depends on your
                application.</b> By default they are Jaxl's own role names, below. An application may instead be configured with
                its OWN role vocabulary, and then those words are the only ones it accepts -- Jaxl's names stop being accepted
                for it, so the two sets never overlap. Either way a 400 on an unrecognised word <b>lists the words your
                application accepts</b>, so one refusal tells you the set.<br/>Jaxl's own names: <br/>MEMBER is an ordinary
                agent and grants no extra permissions.<br/>TEAM grants team administration; IVR grants call-menu
                administration.<br/>PAYMENT is the <b>org manager</b> role -- the same role Jaxl's own tooling grants for it. It
                is the widest of these: billing and orders, plus everything TEAM and IVR grant. Refused with 400 on a deployment
                without the payments app installed.<br/><b>The organization owner is not exempt.</b> To hand over the owner,
                send their address as both org_owner_email and org_member_email with the role they actually hold. For an
                organization THIS endpoint created that is the ordinary no-extra-permissions value -- MEMBER by default, or
                whichever of your own words maps onto it. For one that already existed in Jaxl it is whatever Jaxl granted,
                which you cannot read: send your best guess and the 400 will name the right value in its org_member_role field.
    """

    org_owner_email: str
    org_member_email: str
    org_member_role: str
    additional_properties: Dict[str, Any] = attr.ib(init=False, factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        org_owner_email = self.org_owner_email
        org_member_email = self.org_member_email
        org_member_role = self.org_member_role

        field_dict: Dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "org_owner_email": org_owner_email,
                "org_member_email": org_member_email,
                "org_member_role": org_member_role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: Type[T], src_dict: Dict[str, Any]) -> T:
        d = src_dict.copy()
        org_owner_email = d.pop("org_owner_email")

        org_member_email = d.pop("org_member_email")

        org_member_role = d.pop("org_member_role")

        app_handoff_request_request = cls(
            org_owner_email=org_owner_email,
            org_member_email=org_member_email,
            org_member_role=org_member_role,
        )

        app_handoff_request_request.additional_properties = d
        return app_handoff_request_request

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
