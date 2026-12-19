"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

from typing import Any, Dict, List, Optional, Type, TypeVar

import attr

T = TypeVar("T", bound="AppHandoffError")


@attr.s(auto_attribs=True)
class AppHandoffError:
    """
    Attributes:
        detail (str): Why the request was refused, in English, for a human reading a log. Do not
            parse it; the wording is not a contract.
        org_member_role (Optional[str]): The role this member already holds, when that is what the
            request got wrong; null on every other refusal. A handoff cannot change a settled role,
            so re-sending the same request with this value succeeds.
    """

    detail: str
    org_member_role: Optional[str]
    additional_properties: Dict[str, Any] = attr.ib(init=False, factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        detail = self.detail
        org_member_role = self.org_member_role

        field_dict: Dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "detail": detail,
                "org_member_role": org_member_role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: Type[T], src_dict: Dict[str, Any]) -> T:
        d = src_dict.copy()
        detail = d.pop("detail")

        org_member_role = d.pop("org_member_role")

        app_handoff_error = cls(
            detail=detail,
            org_member_role=org_member_role,
        )

        app_handoff_error.additional_properties = d
        return app_handoff_error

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
