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
    """
    Attributes:
        org_owner_email (str): Email of the organization's owner. Identifies the organization; one
            owner is one organization. The organization is created if the owner has none yet, but
            only when org_member_email is this same address.
        org_member_email (str): Email of the member this handoff is for. Created and added to the
            organization if not a member yet. Must equal org_owner_email on the handoff that creates
            the organization; refused with 400 otherwise.
        org_member_role (str): The member's role. Required. Which words are accepted depends on the
            application: by default Jaxl's own role names, or the application's own vocabulary where
            one is configured. An unrecognised word is refused with a 400 that does not name the
            accepted words.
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
