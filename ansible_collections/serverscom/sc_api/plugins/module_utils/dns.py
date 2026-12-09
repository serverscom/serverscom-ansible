from __future__ import absolute_import, division, print_function
import re

from ansible_collections.serverscom.sc_api.plugins.module_utils.api import (
    APIError404,
    ScApi,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    ModuleError,
    CHANGED,
    NOT_CHANGED,
)


__metaclass__ = type

# Types, which value is a hostname (case-insensitive, trailing dot is optional)
HOSTNAME_TYPES = ["CNAME", "MX", "NS", "ALIAS"]
# Types, which have a single value per name. The API doesn't reject a second
# CNAME for the same name, so the module must update the value, not add one.
SINGLE_VALUE_TYPES = ["CNAME", "ALIAS"]


def resolve_dns_domain(api, domain_id=None, domain_name=None, domain_regex=None):
    """Find a single DNS domain by id, exact name or regex.

    Returns the domain dict, or None if there is no such domain.
    Raises ModuleError if the search is ambiguous.
    """
    if sum(1 for x in (domain_id, domain_name, domain_regex) if x) != 1:
        raise ModuleError(
            "Exactly one of domain_id, domain_name, domain_regex must be specified."
        )
    if domain_id:
        try:
            return api.get_dns_domain(domain_id)
        except APIError404:
            return None
    if domain_name:
        wanted = domain_name.rstrip(".").lower()
        found = [
            d
            for d in api.list_dns_domains(search_pattern=wanted)
            if d["name"].rstrip(".").lower() == wanted
        ]
    else:
        found = [d for d in api.list_dns_domains() if re.match(domain_regex, d["name"])]
    if len(found) > 1:
        names = ", ".join(d["name"] for d in found)
        raise ModuleError(f"Multiple DNS domains found: {names}")
    return found[0] if found else None


def must_resolve_dns_domain(api, **kwargs):
    domain = resolve_dns_domain(api, **kwargs)
    if domain is None:
        raise ModuleError("DNS domain not found.")
    return domain


def normalize_record_name(name, domain_name):
    """Bring a record name to a short form: '@' for the domain itself,
    'www' for both 'www' and 'www.example.com[.]'."""
    name = name.rstrip(".").lower()
    domain = domain_name.rstrip(".").lower()
    if name in ("", "@", domain):
        return "@"
    if name.endswith("." + domain):
        return name[: -len(domain) - 1]
    return name


def api_record_name(name, domain_name):
    """Name to send to the API. It requires names to be within the domain
    (FQDN, as it returns them), '@' is kept for the domain itself."""
    short = normalize_record_name(name, domain_name)
    if short == "@":
        return "@"
    return short + "." + domain_name.rstrip(".").lower()


def normalize_record_data(record_type, data):
    if data is None:
        return None
    if record_type in HOSTNAME_TYPES:
        return data.rstrip(".").lower()
    if record_type == "SRV":
        # "priority weight port target": target is a hostname
        return " ".join(data.split()).rstrip(".").lower()
    return data


def record_matches(record, domain_name, record_type, name, data=None):
    if record["type"] != record_type:
        return False
    if normalize_record_name(record["name"], domain_name) != normalize_record_name(
        name, domain_name
    ):
        return False
    if data is not None:
        return normalize_record_data(record_type, record["data"]) == (
            normalize_record_data(record_type, data)
        )
    return True


class ScDnsDomain:
    def __init__(
        self,
        endpoint,
        token,
        state,
        name,
        domain_id,
        email,
        ttl,
        labels,
        checkmode,
    ):
        self.api = ScApi(token, endpoint)
        self.state = state
        self.name = name
        self.domain_id = domain_id
        self.email = email
        self.ttl = ttl
        self.labels = labels
        self.checkmode = checkmode
        if not name and not domain_id:
            raise ModuleError("Either name or domain_id is required.")

    def find(self):
        if self.domain_id:
            return resolve_dns_domain(self.api, domain_id=self.domain_id)
        return resolve_dns_domain(self.api, domain_name=self.name)

    def state_absent(self, domain):
        if domain is None:
            return {"changed": NOT_CHANGED}
        if not self.checkmode:
            self.api.delete_dns_domain(domain["id"])
        return {"changed": CHANGED}

    def state_present(self, domain):
        if domain is None:
            if not self.name or not self.email:
                raise ModuleError(
                    "Need both name and email to create a new DNS domain."
                )
            if self.checkmode:
                new = {
                    "id": None,
                    "name": self.name,
                    "email": self.email,
                    "ttl": self.ttl,
                    "labels": self.labels or {},
                    "delegation_status": "undelegated",
                }
            else:
                new = self.api.post_dns_domain(
                    self.name, self.email, ttl=self.ttl, labels=self.labels
                )
            return {"changed": CHANGED, "dns_domain": new}
        # Only labels are mutable in the API.
        if self.email is not None and self.email != domain.get("email"):
            raise ModuleError(
                "Email of an existing DNS domain can't be changed "
                f"(current: {domain.get('email')})."
            )
        if self.ttl is not None and self.ttl != domain.get("ttl"):
            raise ModuleError(
                "TTL of an existing DNS domain can't be changed "
                f"(current: {domain.get('ttl')})."
            )
        if self.labels is not None and self.labels != (domain.get("labels") or {}):
            if self.checkmode:
                domain = dict(domain, labels=self.labels)
            else:
                domain = self.api.put_dns_domain(domain["id"], self.labels)
            return {"changed": CHANGED, "dns_domain": domain}
        return {"changed": NOT_CHANGED, "dns_domain": domain}

    def run(self):
        domain = self.find()
        if self.state == "absent":
            return self.state_absent(domain)
        return self.state_present(domain)


class ScDnsDomainsInfo:
    def __init__(
        self, endpoint, token, search_pattern, label_selector, delegation_status
    ):
        self.api = ScApi(token, endpoint)
        self.search_pattern = search_pattern
        self.label_selector = label_selector
        self.delegation_status = delegation_status

    def run(self):
        return {
            "changed": False,
            "dns_domains": list(
                self.api.list_dns_domains(
                    self.search_pattern, self.label_selector, self.delegation_status
                )
            ),
        }


class ScDnsDelegationDataInfo:
    def __init__(self, endpoint, token):
        self.api = ScApi(token, endpoint)

    def run(self):
        return {
            "changed": False,
            "dns_delegation_data": self.api.get_dns_domains_delegation_data(),
        }


class ScDnsRecordsInfo:
    def __init__(
        self,
        endpoint,
        token,
        domain_id,
        domain_name,
        domain_regex,
        record_type,
        name,
    ):
        self.api = ScApi(token, endpoint)
        self.domain_id = domain_id
        self.domain_name = domain_name
        self.domain_regex = domain_regex
        self.record_type = record_type
        self.name = name

    def run(self):
        domain = must_resolve_dns_domain(
            self.api,
            domain_id=self.domain_id,
            domain_name=self.domain_name,
            domain_regex=self.domain_regex,
        )
        records = list(self.api.list_dns_records(domain["id"], self.record_type))
        if self.name:
            wanted = normalize_record_name(self.name, domain["name"])
            records = [
                r
                for r in records
                if normalize_record_name(r["name"], domain["name"]) == wanted
            ]
        return {"changed": False, "dns_domain_id": domain["id"], "dns_records": records}


class ScDnsRecord:
    def __init__(
        self,
        endpoint,
        token,
        state,
        domain_id,
        domain_name,
        domain_regex,
        record_id,
        record_type,
        name,
        data,
        ttl,
        priority,
        checkmode,
    ):
        self.api = ScApi(token, endpoint)
        self.state = state
        self.domain_id = domain_id
        self.domain_name = domain_name
        self.domain_regex = domain_regex
        self.record_id = record_id
        self.record_type = record_type
        self.name = name
        self.data = data
        self.ttl = ttl
        self.priority = priority
        self.checkmode = checkmode
        if state == "present" and not record_id:
            if not all([record_type, name, data]):
                raise ModuleError(
                    "Need type, name and data for state=present "
                    "(or record_id to update an existing record)."
                )
        if state == "absent" and not record_id:
            if not all([record_type, name]):
                raise ModuleError(
                    "Need type and name (or record_id) for state=absent."
                )

    def _changes(self, record, domain):
        """Return the update body for an existing record, empty if no changes."""
        changes = {}
        rtype = record["type"]
        if self.name is not None and normalize_record_name(
            self.name, domain["name"]
        ) != normalize_record_name(record["name"], domain["name"]):
            changes["name"] = api_record_name(self.name, domain["name"])
        if self.data is not None and normalize_record_data(
            rtype, self.data
        ) != normalize_record_data(rtype, record["data"]):
            changes["data"] = self.data
        if self.ttl is not None and self.ttl != record.get("ttl"):
            changes["ttl"] = self.ttl
        if self.priority is not None and self.priority != record.get("priority"):
            changes["priority"] = self.priority
        return changes

    def _update(self, record, domain):
        changes = self._changes(record, domain)
        if not changes:
            return {"changed": NOT_CHANGED, "dns_record": record}
        if self.checkmode:
            return {"changed": CHANGED, "dns_record": dict(record, **changes)}
        updated = self.api.put_dns_record(domain["id"], record["id"], **changes)
        return {"changed": CHANGED, "dns_record": updated}

    def _find_by_id(self, domain):
        try:
            return self.api.get_dns_record(domain["id"], self.record_id)
        except APIError404:
            return None

    def _find_existing(self, domain):
        # single-valued types are identified by type and name only,
        # a different value means "update", not "add one more"
        data = None if self.record_type in SINGLE_VALUE_TYPES else self.data
        found = [
            record
            for record in self.api.list_dns_records(domain["id"], self.record_type)
            if record_matches(record, domain["name"], self.record_type, self.name, data)
        ]
        if len(found) > 1 and self.record_type in SINGLE_VALUE_TYPES:
            ids = ", ".join(r["id"] for r in found)
            raise ModuleError(
                f"Multiple {self.record_type} records found for {self.name} "
                f"(ids: {ids}). Remove the extra ones first."
            )
        return found[0] if found else None

    def state_present(self, domain):
        if self.record_id:
            record = self._find_by_id(domain)
            if record is None:
                raise ModuleError(f"DNS record {self.record_id} not found.")
            if self.record_type and self.record_type != record["type"]:
                raise ModuleError("Type of an existing DNS record can't be changed.")
            return self._update(record, domain)
        record = self._find_existing(domain)
        if record:
            return self._update(record, domain)
        if self.checkmode:
            new = {
                "id": None,
                "domain_id": domain["id"],
                "type": self.record_type,
                "name": api_record_name(self.name, domain["name"]),
                "data": self.data,
                "ttl": self.ttl,
                "priority": self.priority,
            }
        else:
            new = self.api.post_dns_record(
                domain["id"],
                self.record_type,
                api_record_name(self.name, domain["name"]),
                self.data,
                ttl=self.ttl,
                priority=self.priority,
            )
        return {"changed": CHANGED, "dns_record": new}

    def state_absent(self, domain):
        if self.record_id:
            record = self._find_by_id(domain)
            to_delete = [record] if record else []
        else:
            to_delete = [
                r
                for r in self.api.list_dns_records(domain["id"], self.record_type)
                if record_matches(
                    r, domain["name"], self.record_type, self.name, self.data
                )
            ]
        if not self.checkmode:
            for record in to_delete:
                self.api.delete_dns_record(domain["id"], record["id"])
        return {"changed": bool(to_delete), "dns_records": to_delete}

    def run(self):
        domain = resolve_dns_domain(
            self.api,
            domain_id=self.domain_id,
            domain_name=self.domain_name,
            domain_regex=self.domain_regex,
        )
        if domain is None:
            if self.state == "absent":
                # the domain is gone, and so are its records
                return {"changed": NOT_CHANGED, "dns_records": []}
            raise ModuleError("DNS domain not found.")
        if self.state == "absent":
            return self.state_absent(domain)
        return self.state_present(domain)
