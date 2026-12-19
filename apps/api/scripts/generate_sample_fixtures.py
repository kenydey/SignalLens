"""生成合成 fixture（脱敏后入库），供 provider 回归测试离线使用。"""
import json
from datetime import datetime, timezone
from pathlib import Path

from signallens.providers.recorder import save_fixture

ROOT = Path(__file__).resolve().parents[3]
CAPTURED = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>示例新闻</title>
<item><title>某装备制造企业宣布新建华东工厂</title>
<link>https://example-news.example.com/a/1001</link>
<pubDate>Fri, 19 Dec 2026 08:00:00 GMT</pubDate>
<description>扩建产能以满足新订单。</description></item>
<item><title>某工业软件公司发布新一代平台</title>
<link>https://example-news.example.com/a/1002</link>
<pubDate>Thu, 18 Dec 2026 09:00:00 GMT</pubDate>
<description>产品发布与客户签约。</description></item>
</channel></rss>"""

CNINFO = {
    "announcements": [
        {"announcementTitle": "关于投资建设新生产基地的公告", "secName": "示例股份",
         "adjunctUrl": "finalpage/2026-12-19/1212345678.PDF",
         "announcementTime": 1766102400000, "announcementTypeName": "重大投资"},
        {"announcementTitle": "关于签署重大合同的公告", "secName": "示例科技",
         "adjunctUrl": "finalpage/2026-12-18/1212345679.PDF",
         "announcementTime": 1766016000000, "announcementTypeName": "重大合同"},
    ]
}

CCGP_HTML = """<html><body>
<ul class="vT-srch-result-list-bid">
<li><a href="http://www.ccgp.gov.cn/cggg/dfgg/zbgg/202612/t20261219_1.htm">某市政务云平台采购项目中标公告</a><span>某市财政局 2026-12-19</span></li>
<li><a href="http://www.ccgp.gov.cn/cggg/dfgg/zbgg/202612/t20261218_2.htm">某县智慧园区项目公开招标公告</a><span>某县机关事务局 2026-12-18</span></li>
</ul></body></html>"""

SEC = {
    "hits": {"hits": [
        {"_source": {"display_names": ["Example Corp"], "adsh": "0000000000-26-000001",
                     "file_date": "2026-12-19"}},
    ]},
}


def main() -> int:
    out = ROOT / "fixtures"
    save_fixture(out / "google_news_sample.json", RSS, provider="google_news",
                 operation="search:rss", terms_status="approved", captured_at=CAPTURED)
    save_fixture(out / "cninfo_sample.json", CNINFO, provider="cninfo",
                 operation="search:announcements", terms_status="approved", captured_at=CAPTURED)
    save_fixture(out / "ccgp_sample.json", CCGP_HTML, provider="ccgp",
                 operation="search:list_page", terms_status="unreviewed", captured_at=CAPTURED)
    save_fixture(out / "sec_edgar_sample.json", SEC, provider="sec_edgar",
                 operation="search:fulltext", terms_status="approved", captured_at=CAPTURED)
    print("fixtures written to", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
