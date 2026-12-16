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
    """Why a handoff was refused, with the role named as a field.

    This shape is documented as a response rather than left undeclared
    because of what happened when it was not. The role the member already
    holds was stated only inside the English of `detail`, the first
    integrator needed it to recover, and they got it with a regular
    expression over our sentence -- which quietly turns our wording into an
    API, and makes the next person who improves that sentence the person who
    broke their client.

    **Every refusal this action gives uses this shape**, so the fields are
    always present and `org_member_role` is simply `null` on the refusals
    that have no role to report. A uniform body with a null in it is easier
    to consume than a body whose keys depend on which error you got.

    One shape is deliberately NOT this one: a request that fails FIELD
    validation (a missing address, a role outside the choices) never reaches
    here. DRF answers those with its own `{field: [messages]}` body, which is
    ordinary framework behaviour and is left alone.

        Attributes:
            detail (str): Why the request was refused, in English, for a human reading a log. <br/>Do not parse this -- the
                wording is not a contract.
            org_member_role (Optional[str]): The role this member already holds, when that is what the request got wrong;
                null on every other refusal. <br/>A handoff cannot change a settled role, so this is also the answer: re-send
                the same request with THIS value to succeed. <br/>Worth storing on your side -- a member whose role you have to
                be told is a member whose role your UI is showing wrongly.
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
