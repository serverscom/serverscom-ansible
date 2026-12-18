# Copyright (c) 2026 Servers.com
# GNU General Public License v3.0+
# (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
import pytest
import mock
from ansible_collections.serverscom.sc_api.plugins.module_utils.api import (
    APIError404,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    ModuleError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils import dns
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsDomain,
    ScDnsRecord,
    ScDnsRecordsInfo,
    api_record_name,
    normalize_record_name,
    normalize_record_data,
    record_matches,
    resolve_dns_domain,
)


__metaclass__ = type

DOMAIN = {
    "id": "d1",
    "name": "example.com",
    "email": "a@example.com",
    "ttl": 3600,
    "labels": {},
}
REC_A = {
    "id": "r1",
    "type": "A",
    "name": "www",
    "data": "192.0.2.1",
    "ttl": 300,
    "priority": None,
}
REC_MX = {
    "id": "r2",
    "type": "MX",
    "name": "@",
    "data": "mail.example.com",
    "ttl": 300,
    "priority": 10,
}


@pytest.fixture
def api():
    with mock.patch.object(dns, "ScApi") as cls:
        yield cls.return_value


def domain_handler(api, **kwargs):
    params = dict(
        endpoint="e",
        token="t",
        state="present",
        name="example.com",
        domain_id=None,
        email="a@example.com",
        ttl=None,
        labels=None,
        checkmode=False,
    )
    params.update(kwargs)
    return ScDnsDomain(**params)


def record_handler(api, **kwargs):
    params = dict(
        endpoint="e",
        token="t",
        state="present",
        domain_id=None,
        domain_name="example.com",
        domain_regex=None,
        record_id=None,
        record_type="A",
        name="www",
        data="192.0.2.1",
        ttl=None,
        priority=None,
        checkmode=False,
    )
    params.update(kwargs)
    return ScDnsRecord(**params)


# ─── normalization ───


@pytest.mark.parametrize(
    "name,expected",
    [
        ("@", "@"),
        ("example.com", "@"),
        ("EXAMPLE.com.", "@"),
        ("", "@"),
        ("www", "www"),
        ("www.example.com", "www"),
        ("WWW.Example.Com.", "www"),
        ("a.b", "a.b"),
        ("notexample.com", "notexample.com"),
    ],
)
def test_normalize_record_name(name, expected):
    assert normalize_record_name(name, "example.com") == expected


@pytest.mark.parametrize(
    "name,expected",
    [
        ("@", "example.com"),
        ("example.com.", "example.com"),
        ("www", "www.example.com"),
        ("WWW.example.com", "www.example.com"),
        ("*.s3.test", "*.s3.test.example.com"),
        ("*.s3.test.example.com", "*.s3.test.example.com"),
    ],
)
def test_api_record_name(name, expected):
    assert api_record_name(name, "example.com") == expected


def test_record_create_sends_fqdn_for_wildcard(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.return_value = {}
    record_handler(api, name="*.s3.test", ttl=60).run()
    assert api.post_dns_record.call_args.args[2] == "*.s3.test.example.com"


def test_normalize_record_data():
    assert normalize_record_data("CNAME", "Foo.Example.com.") == "foo.example.com"
    assert normalize_record_data("SRV", "10  5 80  T.example.com.") == (
        "10 5 80 t.example.com"
    )
    assert normalize_record_data("TXT", "Some Text.") == "Some Text."
    assert normalize_record_data("A", None) is None


def test_record_matches():
    assert record_matches(REC_A, "example.com", "A", "www.example.com", "192.0.2.1")
    assert record_matches(REC_A, "example.com", "A", "www")
    assert not record_matches(REC_A, "example.com", "AAAA", "www")
    assert not record_matches(REC_A, "example.com", "A", "www", "192.0.2.2")
    assert not record_matches(REC_A, "example.com", "A", "api")


# ─── resolve_dns_domain ───


def test_resolve_requires_exactly_one(api):
    with pytest.raises(ModuleError):
        resolve_dns_domain(api)
    with pytest.raises(ModuleError):
        resolve_dns_domain(api, domain_id="d1", domain_name="x")


def test_resolve_by_id_not_found(api):
    api.get_dns_domain.side_effect = APIError404("m", "u", 404)
    assert resolve_dns_domain(api, domain_id="d1") is None


def test_resolve_by_name_exact(api):
    api.list_dns_domains.return_value = iter(
        [{"id": "d2", "name": "sub.example.com"}, DOMAIN]
    )
    assert resolve_dns_domain(api, domain_name="Example.com.") == DOMAIN
    api.list_dns_domains.assert_called_once_with(search_pattern="example.com")


def test_resolve_by_regex_ambiguous(api):
    api.list_dns_domains.return_value = iter(
        [{"id": "1", "name": "a.com"}, {"id": "2", "name": "ab.com"}]
    )
    with pytest.raises(ModuleError, match="Multiple"):
        resolve_dns_domain(api, domain_regex="a")


# ─── dns_domain ───


def test_domain_create(api):
    api.list_dns_domains.return_value = iter([])
    api.post_dns_domain.return_value = DOMAIN
    result = domain_handler(api, ttl=3600, labels={"a": "b"}).run()
    assert result == {"changed": True, "dns_domain": DOMAIN}
    api.post_dns_domain.assert_called_once_with(
        "example.com", "a@example.com", ttl=3600, labels={"a": "b"}
    )


def test_domain_create_checkmode(api):
    api.list_dns_domains.return_value = iter([])
    result = domain_handler(api, checkmode=True).run()
    assert result["changed"] is True
    api.post_dns_domain.assert_not_called()


def test_domain_create_needs_email(api):
    api.list_dns_domains.return_value = iter([])
    with pytest.raises(ModuleError, match="email"):
        domain_handler(api, email=None).run()


def test_domain_present_unchanged(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    result = domain_handler(api, ttl=3600, labels={}).run()
    assert result == {"changed": False, "dns_domain": DOMAIN}
    api.put_dns_domain.assert_not_called()


def test_domain_email_differs(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    with pytest.raises(ModuleError, match="Email"):
        domain_handler(api, email="other@example.com").run()


def test_domain_ttl_differs(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    with pytest.raises(ModuleError, match="TTL"):
        domain_handler(api, ttl=60).run()


def test_domain_labels_update(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.put_dns_domain.return_value = dict(DOMAIN, labels={"a": "b"})
    result = domain_handler(api, labels={"a": "b"}).run()
    assert result["changed"] is True
    api.put_dns_domain.assert_called_once_with("d1", {"a": "b"})


def test_domain_absent(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    result = domain_handler(api, state="absent").run()
    assert result == {"changed": True}
    api.delete_dns_domain.assert_called_once_with("d1")


def test_domain_absent_checkmode(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    assert domain_handler(api, state="absent", checkmode=True).run()["changed"]
    api.delete_dns_domain.assert_not_called()


def test_domain_absent_missing(api):
    api.list_dns_domains.return_value = iter([])
    assert domain_handler(api, state="absent").run() == {"changed": False}


# ─── dns_record ───


def test_record_requires_args(api):
    with pytest.raises(ModuleError):
        record_handler(api, data=None)
    with pytest.raises(ModuleError):
        record_handler(api, state="absent", name=None)


def test_record_create(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.return_value = REC_A
    result = record_handler(api, ttl=300).run()
    assert result == {
        "changed": True,
        "dns_record": REC_A,
        "dns_records": [REC_A],
        "dns_records_removed": [],
    }
    api.post_dns_record.assert_called_once_with(
        "d1", "A", "www.example.com", "192.0.2.1", ttl=300, priority=None
    )


def test_record_create_checkmode(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    assert record_handler(api, checkmode=True).run()["changed"]
    api.post_dns_record.assert_not_called()


def test_record_unchanged_with_fqdn_name(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A])
    result = record_handler(api, name="www.example.com", ttl=300).run()
    assert result["changed"] is False
    api.put_dns_record.assert_not_called()
    api.post_dns_record.assert_not_called()


REC_CNAME = {
    "id": "r5",
    "type": "CNAME",
    "name": "alias.example.com",
    "data": "target1.example.com",
    "ttl": 60,
    "priority": 0,
}


def test_cname_unchanged(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_CNAME])
    result = record_handler(
        api, record_type="CNAME", name="alias", data="Target1.example.com.", ttl=60
    ).run()
    assert result["changed"] is False
    api.post_dns_record.assert_not_called()


def test_cname_target_change_updates_not_adds(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_CNAME])
    api.put_dns_record.return_value = dict(REC_CNAME, data="target2.example.com")
    result = record_handler(
        api, record_type="CNAME", name="alias", data="target2.example.com"
    ).run()
    assert result["changed"] is True
    api.put_dns_record.assert_called_once_with("d1", "r5", data="target2.example.com")
    api.post_dns_record.assert_not_called()


def test_alias_target_change_updates_not_adds(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    rec = dict(REC_CNAME, type="ALIAS")
    api.list_dns_records.return_value = iter([rec])
    api.put_dns_record.return_value = rec
    record_handler(api, record_type="ALIAS", name="alias", data="t2.example.com").run()
    api.put_dns_record.assert_called_once_with("d1", "r5", data="t2.example.com")
    api.post_dns_record.assert_not_called()


def test_cname_duplicates_fail(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_CNAME, dict(REC_CNAME, id="r6")])
    with pytest.raises(ModuleError, match="Multiple CNAME"):
        record_handler(api, record_type="CNAME", name="alias", data="x.example.com").run()


def test_cname_created_when_missing(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.return_value = REC_CNAME
    record_handler(api, record_type="CNAME", name="alias", data="t.example.com").run()
    api.post_dns_record.assert_called_once()


def test_a_record_other_value_still_adds(api):
    """Multi-valued types keep the 'add one more' behaviour."""
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A])
    api.post_dns_record.return_value = {}
    record_handler(api, data="192.0.2.77").run()
    api.post_dns_record.assert_called_once()
    api.put_dns_record.assert_not_called()


def test_record_other_value_is_new_record(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A])
    api.post_dns_record.return_value = {}
    record_handler(api, data="192.0.2.2").run()
    api.post_dns_record.assert_called_once()


def test_record_ttl_update(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A])
    api.put_dns_record.return_value = dict(REC_A, ttl=60)
    result = record_handler(api, ttl=60).run()
    assert result["changed"] is True
    api.put_dns_record.assert_called_once_with("d1", "r1", ttl=60)


def test_record_priority_update_mx(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_MX])
    api.put_dns_record.return_value = dict(REC_MX, priority=20)
    result = record_handler(
        api, record_type="MX", name="@", data="Mail.example.com.", priority=20
    ).run()
    assert result["changed"] is True
    api.put_dns_record.assert_called_once_with("d1", "r2", priority=20)


def test_record_by_id_update(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.get_dns_record.return_value = REC_A
    api.put_dns_record.return_value = dict(REC_A, data="192.0.2.9")
    result = record_handler(
        api, record_id="r1", record_type=None, name=None, data="192.0.2.9"
    ).run()
    assert result["changed"] is True
    api.put_dns_record.assert_called_once_with("d1", "r1", data="192.0.2.9")


def test_record_by_id_type_mismatch(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.get_dns_record.return_value = REC_A
    with pytest.raises(ModuleError, match="Type"):
        record_handler(api, record_id="r1", record_type="TXT").run()


def test_record_by_id_missing(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.get_dns_record.side_effect = APIError404("m", "u", 404)
    with pytest.raises(ModuleError, match="not found"):
        record_handler(api, record_id="r1").run()


def test_record_domain_missing(api):
    api.list_dns_domains.return_value = iter([])
    with pytest.raises(ModuleError, match="domain not found"):
        record_handler(api).run()


def test_record_absent_domain_missing(api):
    api.list_dns_domains.return_value = iter([])
    result = record_handler(api, state="absent", data=None).run()
    assert result == {"changed": False, "dns_records": []}


def test_record_absent_by_name_and_type(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    second = dict(REC_A, id="r3", data="192.0.2.3")
    api.list_dns_records.return_value = iter([REC_A, second])
    result = record_handler(api, state="absent", data=None).run()
    assert result["changed"] is True
    assert [c.args for c in api.delete_dns_record.call_args_list] == [
        ("d1", "r1"),
        ("d1", "r3"),
    ]


def test_record_absent_limited_by_data(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    second = dict(REC_A, id="r3", data="192.0.2.3")
    api.list_dns_records.return_value = iter([REC_A, second])
    record_handler(api, state="absent", data="192.0.2.3").run()
    api.delete_dns_record.assert_called_once_with("d1", "r3")


def test_record_absent_nothing(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    result = record_handler(api, state="absent", data=None).run()
    assert result == {"changed": False, "dns_records": []}


def test_record_absent_checkmode(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A])
    result = record_handler(api, state="absent", data=None, checkmode=True).run()
    assert result["changed"] is True
    api.delete_dns_record.assert_not_called()


def test_records_info_name_filter(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([REC_A, REC_MX])
    result = ScDnsRecordsInfo(
        "e", "t", None, "example.com", None, None, "www.example.com"
    ).run()
    assert result["dns_records"] == [REC_A]
    assert result["dns_domain_id"] == "d1"


def rec(rid, data, rtype="A", name="www", ttl=300):
    return {
        "id": rid,
        "type": rtype,
        "name": name + ".example.com",
        "data": data,
        "ttl": ttl,
        "priority": None,
    }


def test_record_list_adds_only_missing(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1")])
    api.post_dns_record.side_effect = lambda *a, **k: {"id": "new", "data": a[3]}
    result = record_handler(api, data=["192.0.2.1", "192.0.2.2"]).run()
    assert result["changed"]
    api.post_dns_record.assert_called_once_with(
        "d1", "A", "www.example.com", "192.0.2.2", ttl=None, priority=None
    )
    assert [r["data"] for r in result["dns_records"]] == ["192.0.2.1", "192.0.2.2"]
    assert result["dns_record"]["id"] == "r1"
    assert result["dns_records_removed"] == []
    api.delete_dns_record.assert_not_called()


def test_record_list_unchanged(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1"), rec("r2", "192.0.2.2")])
    result = record_handler(api, data=["192.0.2.2", "192.0.2.1"], ttl=300).run()
    assert result["changed"] is False
    api.post_dns_record.assert_not_called()
    api.put_dns_record.assert_not_called()


def test_record_without_replace_keeps_other_records(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1")])
    api.post_dns_record.return_value = {"id": "new"}
    record_handler(api, data="192.0.2.9").run()
    api.delete_dns_record.assert_not_called()


def test_record_replace_removes_other_values(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter(
        [rec("r1", "192.0.2.1"), rec("r2", "192.0.2.2"), rec("r3", "192.0.2.3")]
    )
    api.post_dns_record.return_value = {"id": "new", "data": "192.0.2.9"}
    result = record_handler(api, data=["192.0.2.2", "192.0.2.9"], solo=True).run()
    assert result["changed"]
    assert sorted(c.args[1] for c in api.delete_dns_record.call_args_list) == ["r1", "r3"]
    assert [r["id"] for r in result["dns_records_removed"]] == ["r1", "r3"]
    api.post_dns_record.assert_called_once()


def test_record_replace_only_removing_is_a_change(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1"), rec("r2", "192.0.2.2")])
    result = record_handler(api, data="192.0.2.1", solo=True).run()
    assert result["changed"]
    api.delete_dns_record.assert_called_once_with("d1", "r2")
    api.post_dns_record.assert_not_called()


def test_record_replace_unchanged(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1")])
    result = record_handler(api, data="192.0.2.1", solo=True).run()
    assert result["changed"] is False
    api.delete_dns_record.assert_not_called()


def test_record_replace_checkmode_changes_nothing(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([rec("r1", "192.0.2.1")])
    result = record_handler(api, data="192.0.2.2", solo=True, checkmode=True).run()
    assert result["changed"]
    assert [r["id"] for r in result["dns_records_removed"]] == ["r1"]
    api.delete_dns_record.assert_not_called()
    api.post_dns_record.assert_not_called()


def test_aaaa_records(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.side_effect = lambda *a, **k: {"id": "n", "data": a[3]}
    result = record_handler(
        api, record_type="AAAA", data=["2001:db8::1", "2001:db8::2"]
    ).run()
    assert api.post_dns_record.call_count == 2
    assert len(result["dns_records"]) == 2


def test_record_string_data_is_not_split_by_commas(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.return_value = {"id": "n"}
    record_handler(api, record_type="TXT", data="a=1,b=2").run()
    assert api.post_dns_record.call_args.args[3] == "a=1,b=2"


def test_record_duplicate_values_are_added_once(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter([])
    api.post_dns_record.return_value = {"id": "n"}
    record_handler(api, data=["192.0.2.1", "192.0.2.1"]).run()
    api.post_dns_record.assert_called_once()


def test_record_cname_replace_removes_duplicates(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter(
        [
            rec("c1", "t1.example.com", "CNAME", "alias"),
            rec("c2", "t2.example.com", "CNAME", "alias"),
        ]
    )
    api.put_dns_record.return_value = {"id": "c1"}
    result = record_handler(
        api, record_type="CNAME", name="alias", data="t3.example.com", solo=True
    ).run()
    assert result["changed"]
    api.put_dns_record.assert_called_once_with("d1", "c1", data="t3.example.com")
    api.delete_dns_record.assert_called_once_with("d1", "c2")


def test_record_absent_limited_by_values(api):
    api.list_dns_domains.return_value = iter([DOMAIN])
    api.list_dns_records.return_value = iter(
        [rec("r1", "192.0.2.1"), rec("r2", "192.0.2.2"), rec("r3", "192.0.2.3")]
    )
    result = record_handler(api, state="absent", data=["192.0.2.1", "192.0.2.3"]).run()
    assert [c.args[1] for c in api.delete_dns_record.call_args_list] == ["r1", "r3"]
    assert result["changed"]


def test_record_invalid_combinations(api):
    with pytest.raises(ModuleError):
        record_handler(api, state="absent", solo=True)
    with pytest.raises(ModuleError):
        record_handler(api, record_id="r1", solo=True)
    with pytest.raises(ModuleError):
        record_handler(api, record_id="r1", data=["a", "b"])
    with pytest.raises(ModuleError):
        record_handler(api, record_type="CNAME", data=["a.example.com", "b.example.com"])
    with pytest.raises(ModuleError):
        record_handler(api, data=[{"x": 1}])
