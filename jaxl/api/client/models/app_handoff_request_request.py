"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Type, TypeVar

import attr

from ..models.org_member_role_enum import OrgMemberRoleEnum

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
            org_member_role (OrgMemberRoleEnum):
    """

    org_owner_email: str
    org_member_email: str
    org_member_role: OrgMemberRoleEnum
    additional_properties: Dict[str, Any] = attr.ib(init=False, factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        org_owner_email = self.org_owner_email
        org_member_email = self.org_member_email
        org_member_role = self.org_member_role.value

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

        org_member_role = OrgMemberRoleEnum(d.pop("org_member_role"))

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
