from urllib.error import HTTPError

import pandas as pd
import pytest

from market_monitor import universe


@pytest.mark.parametrize('header,rows', [
    ('ticker,start_date,end_date', 'BRK.B,2010-02-16,\nAAA,2009-01-01,2010-01-01\n'),
    ('ticker,company,start_date,end_date', 'BRK.B,Berkshire,2010-02-16,\nAAA,"Name, Inc.",2009-01-01,2010-01-01\n'),
    ('end_date,ticker,start_date,company', ',BRK.B,2010-02-16,Berkshire\n2010-01-01,AAA,2009-01-01,Name\n'),
])
def test_membership_schema_and_exclusive_end(header, rows):
    members = universe.parse_membership(header + '\n' + rows)
    assert list(members.symbol) == ['BRK-B', 'AAA']
    assert pd.isna(members.iloc[0].end)
    dates = pd.to_datetime(['2008-12-31','2009-01-01','2009-12-31','2010-01-01'])
    assert list(universe.membership_mask(members, 'AAA', dates)) == [False, True, True, False]


@pytest.mark.parametrize('text', [
    '<html>404</html>', 'ticker,company,start_date\nA,Acme,2000-01-01\n',
    'ticker,company,start_date,end_date\nA,Acme,not-a-date,\n',
    'ticker,start_date,end_date\n,2000-01-01,\n',
    'ticker,start_date,end_date\nA,,\n',
    'ticker,start_date,end_date\nA,2000-01-01,1999-01-01\n',
])
def test_invalid_membership_is_rejected(text):
    with pytest.raises(ValueError):
        universe.parse_membership(text)


def test_fetch_uses_renamed_source():
    new_url = 'https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Ticker%20Intervals.csv'
    def get(url):
        if url != new_url:
            raise HTTPError(url, 404, 'Not Found', None, None)
        return 'ticker,company,start_date,end_date\nA,Acme,2000-01-01,\n'
    assert list(universe.fetch_sp500(get).symbol) == ['A']


def test_http_error_names_membership_source():
    def get(url):
        raise HTTPError(url, 404, 'Not Found', None, None)
    with pytest.raises(RuntimeError, match=r'S&P 500.*https://.*404'):
        universe.fetch_sp500(get)
