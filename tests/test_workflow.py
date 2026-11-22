from src.game_backend import PlayerAsset, moderation_decision


def test_untitled_player_asset_enters_moderation_queue() -> None:
    asset = PlayerAsset("p-1", "a-1", "  ", "castle")
    decision = moderation_decision(asset)
    assert decision is not None
    assert decision.reason == "missing title"
    assert decision.priority == 1

