import pytest

from app.contracts import ReadinessStatus
from app.decision import Route, route_for


@pytest.mark.parametrize(
    ("status", "route"),
    [
        (ReadinessStatus.READY, Route.SIMULATE),
        (ReadinessStatus.NOT_READY, Route.INVESTIGATE),
        (ReadinessStatus.ERROR, Route.CONTROLLED_FAILURE),
        (ReadinessStatus.UNSUPPORTED, Route.HUMAN_REFERRAL),
    ],
)
def test_each_status_has_one_route(status: ReadinessStatus, route: Route) -> None:
    assert route_for(status) is route


def test_every_status_is_routed() -> None:
    assert {route_for(s) for s in ReadinessStatus} == set(Route)


def test_unknown_status_raises() -> None:
    with pytest.raises(AssertionError):
        route_for("SOMETHING_ELSE")  # type: ignore[arg-type]
