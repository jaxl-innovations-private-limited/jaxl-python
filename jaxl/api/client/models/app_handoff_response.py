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
    """
    Attributes:
        ticket (str): One-shot handoff ticket. Pass it to the browser, which sends it to
            /v1/apps/context/. Valid for seconds and refused on second use.
        organization_id (int): Organization resolved or created for org_owner_email.
        org_employee_id (int): The member's employment in this organization, by id. This is the id
            the organization's employee list reports, so join on it directly. It is not the AppUser
            id, which reaches you as app.user.app_user_id in the context this ticket buys.
        org_member_role (str): The role the member holds after this call, in the same vocabulary you
            sent. A role is settled on a member's first handoff, and a later handoff that sends a
            different role is refused with 400. Display this value rather than the one your own UI
            collected.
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
