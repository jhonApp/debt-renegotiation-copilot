"""Conditional routing on the readiness status (HLD section 4). Exhaustive by construction."""

from __future__ import annotations

from enum import StrEnum

from app.contracts import ReadinessStatus


class Route(StrEnum):
    SIMULATE = "SIMULATE"
    INVESTIGATE = "INVESTIGATE"
    CONTROLLED_FAILURE = "CONTROLLED_FAILURE"
    HUMAN_REFERRAL = "HUMAN_REFERRAL"


def route_for(status: ReadinessStatus) -> Route:
    match status:
        case ReadinessStatus.READY:
            return Route.SIMULATE
        case ReadinessStatus.NOT_READY:
            return Route.INVESTIGATE
        case ReadinessStatus.ERROR:
            return Route.CONTROLLED_FAILURE
        case ReadinessStatus.UNSUPPORTED:
            return Route.HUMAN_REFERRAL
        case _:
            raise AssertionError(f"unhandled readiness status: {status!r}")
