import pytest

from core.creators import (
    add_creator,
    get_creator,
    get_creator_by_handle,
    list_creators,
    update_creator,
)


def test_add_get_and_handle_normalization(tmp_platform):
    creator_id = add_creator("@SomeCreator ", platform="twitch", notes="from campaign X")
    creator = get_creator(creator_id)
    assert creator["handle"] == "SomeCreator"
    assert creator["permission_status"] == "none"  # safe default
    assert get_creator_by_handle("@somecreator") is None  # case-sensitive by design
    assert get_creator_by_handle("SomeCreator")["id"] == creator_id


def test_validation(tmp_platform):
    with pytest.raises(ValueError):
        add_creator("   ")
    with pytest.raises(ValueError):
        add_creator("ok", permission_status="besties")
    creator_id = add_creator("ok")
    with pytest.raises(ValueError):
        update_creator(creator_id, permission_status="nope")


def test_duplicate_handle_rejected(tmp_platform):
    add_creator("dupe")
    with pytest.raises(ValueError, match="already exists"):
        add_creator("@dupe")


def test_update_and_list(tmp_platform):
    a = add_creator("alpha")
    add_creator("beta")
    update_creator(a, permission_status="official", notes="joined program")
    assert get_creator(a)["permission_status"] == "official"
    assert [c["handle"] for c in list_creators()] == ["alpha", "beta"]
