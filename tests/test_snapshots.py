import snapshots as SN


def test_pick_reference_prefers_week_old_then_oldest_previous_day():
    names = [("2026-12-01", "0004", "a"), ("2026-12-08", "2125", "b"), ("2026-12-10", "1740", "c"),
             ("2026-12-16", "0004", "d")]
    assert SN.pick_reference(names, "2026-12-16") == "b"
    assert SN.pick_reference(names[2:], "2026-12-16") == "c"
    assert SN.pick_reference(names[3:], "2026-12-16") is None   # jamais le jour même


def test_roundtrip_and_apply(tmp_path):
    comp = [{"id": "MMM", "score": 71, "signal": "Achat", "sk_last_q": "2026-09-30"},
            {"id": "EOG", "score": 100, "signal": "Vente forte", "sk_last_q": "2026-09-30"}]
    SN.save(str(tmp_path), comp, "2026-12-08 21:25")
    gen, rows = SN.reference(str(tmp_path), "2026-12-16")
    assert gen == "2026-12-08 21:25" and rows["MMM"]["score"] == 71
    new = [{"id": "MMM", "score": 78, "sk_last_q": "2026-12-31"}, {"id": "EOG", "score": 90, "sk_last_q": "2026-09-30"},
           {"id": "NEW", "score": 50}]
    SN.apply_previous(new, rows)
    assert new[0]["score_prev"] == 71 and new[0]["sk_new"] and not new[1]["sk_new"]
    assert new[2]["score_prev"] is None and new[2]["sk_new"] is False


def test_legacy_snapshot_is_readable(tmp_path):
    import json
    (tmp_path / "2026-12-01.json").write_text(json.dumps({"generated": "2026-12-01 00:04",
                                                          "companies": [{"id": "MU", "score": 100}]}))
    gen, rows = SN.reference(str(tmp_path), "2026-12-16")
    assert gen == "2026-12-01 00:04" and rows["MU"]["score"] == 100


def test_old_signal_labels_become_descriptive(tmp_path):
    assert SN.norm_signal("Achat fort") == "Très positive" and SN.norm_signal("Vente") == "Négative"
    assert SN.norm_signal("Neutre") == "Neutre" and SN.norm_signal(None) is None
    comp = [{"id": "MMM", "score": 71, "signal": "Achat"}, {"id": "EOG", "score": 100, "signal": "Vente forte"}]
    SN.save(str(tmp_path), comp, "2026-12-08 21:25")
    _, rows = SN.reference(str(tmp_path), "2026-12-16")
    assert rows["MMM"]["signal"] == "Positive" and rows["EOG"]["signal"] == "Très négative"
    assert set(SN.LEGACY_SIGNAL.values()) <= set(SN.SIGNALS)
