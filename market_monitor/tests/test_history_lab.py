import json

import pandas as pd
import pytest

from market_monitor.history_lab import fed_rows, fr_page, take_events, train_and_test, vix_series


def test_primary_archive_parsers_reject_cross_host():
    raw = b'<a href="/newsevents/pressreleases/monetary20260501a.htm">A</a><a href="https://bad.example">B</a>'
    assert fed_rows(raw, 2026)[0]["published"] == "2026-05-01"
    with pytest.raises(ValueError):
        fed_rows(raw, 2024)
    row = {"document_number": "a", "html_url": "https://www.federalregister.gov/d/a",
           "publication_date": "2026-05-01"}
    assert fr_page(json.dumps({"count": 1, "results": [row]}).encode())[0][0]["id"] == "fr:a"
    row["html_url"] = "https://outside.example/a"
    with pytest.raises(ValueError):
        fr_page(json.dumps({"count": 1, "results": [row]}).encode())
    with pytest.raises(ValueError):
        vix_series(b"DATE,CLOSE\n01/02/2025,0\n")


def test_next_session_features_and_no_label_on_missing_quotes():
    cal = pd.bdate_range("2023-10-16", periods=70)
    q = pd.Series([20.0 + x / 10 for x in range(len(cal))], index=cal)
    rec = [{"published": str(cal[29].date()), "source": "fomc_press"},
           {"published": str(cal[29].date()), "source": "presidential_document"}]
    t = take_events(rec, q, cal).iloc[0]
    assert t.entry == cal[30] and t.outcome_day == cal[35] and t.vix_band == int(q[cal[29]] // 5)
    assert (t.fed, t.presidential) == (1, 1)
    assert take_events(rec, q.drop(cal[33]), cal).empty


def test_holdout_does_not_train_on_crossing_labels_and_skips_overlap():
    days = pd.bdate_range("2021-01-01", periods=1200)
    split = "2024-01-01"
    rows = pd.DataFrame(
        dict(entry=t, outcome_day=days[i+5], vix_band=3+i%2, change_5=(i%5)/50,
             stdev_20=.02, fed=i%3==0, presidential=i%4==0, target=int(i%5==0))
        for i,t in enumerate(days[:-5]))
    r = train_and_test(rows, split)
    assert r["train"] == sum(rows["outcome_day"] < split)
    assert r["test_nonoverlap"] < sum(rows["entry"] >= split) / 4
    assert r["status"] == "wyłącznie badanie historyczne"
    assert set(r["vix_only"]) == set(r["vix_and_events"]) == {"brier", "auc"}


def test_continuous_only_retrains_when_label_matures():
    from market_monitor.history_lab import continuous_train
    d = pd.bdate_range("2025-01-02", periods=94)
    rows = pd.DataFrame(
        dict(entry=t, outcome_day=d[i+5], vix_band=3+i%2, change_5=.01*i,
             stdev_20=.02, target=int(i%5==0)) for i,t in enumerate(d[:-5]))
    m, s = continuous_train(rows, None, d[-2])
    assert m["dataset_rows"] == len(rows) - 1 and s.startswith("wytrenowano")
    same, reason = continuous_train(rows, m, d[-2])
    assert same is m and reason.startswith("bez nowych")
    new, reason = continuous_train(rows, m, d[-1])
    assert new["dataset_rows"] == len(rows) and new["new_rows"] == 1 and reason.startswith("wytrenowano")
    with pytest.raises(ValueError):
        continuous_train(rows.iloc[1:], new, d[-1])
    with pytest.raises(ValueError):
        continuous_train(rows, new, d[-2])


def test_continuous_skips_cleanly_when_vix_not_published_yet(tmp_path, monkeypatch, capsys):
    # VIX z Cboe pojawia się z opóźnieniem po sesji: wtedy przebieg kończy się bez błędu
    # (exit 0), niczego nie trenuje i nie nadpisuje zapisanego modelu ani raportu.
    from market_monitor import history_lab, sessions
    end = pd.Timestamp("2026-12-16")
    monkeypatch.setattr(sessions, "last_closed", lambda now=None: end)
    raw = b"DATE,OPEN,HIGH,LOW,CLOSE\n12/14/2026,20,21,19,20\n12/15/2026,20,21,19,20.5\n"
    calls = []
    monkeypatch.setattr(history_lab, "download", lambda url: calls.append(url) or raw)
    (tmp_path / "paper-risk-model.json").write_text('{"keep": 1}')
    history_lab.main(["--out", str(tmp_path), "--continuous"])
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["only_paper"] is True and out["session"] == "2026-12-16"
    assert "VIX" in out["status"] and "bez treningu" in out["status"]
    assert calls == [history_lab.VIX]
    assert (tmp_path / "paper-risk-model.json").read_text() == '{"keep": 1}'
    assert not (tmp_path / "research-report.json").exists()
