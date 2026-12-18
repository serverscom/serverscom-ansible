#!/usr/bin/python
# -*- coding: utf-8 -*-
# (c) 2026, Servers.com
# GNU General Public License v3.0
# (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

ANSIBLE_METADATA = {
    "metadata_version": "1.1",
    "status": ["preview"],
    "supported_by": "community",
}

DOCUMENTATION = """
---
module: dns_record
version_added: "1.3.0"
author: "Pavel Krasheninnikov (@krav)"
short_description: Manage DNS records
description: >
    Create, update or delete DNS records of a domain in an idempotent way. SOA and PTR records can't be managed.

extends_documentation_fragment: serverscom.sc_api.api_auth

options:
    domain_id:
      type: str
      description:
        - ID of the DNS domain.
        - Exactly one of I(domain_id), I(domain_name), I(domain_regex) is required.
    domain_name:
      type: str
      description:
        - Exact name of the DNS domain (case insensitive).
        - Exactly one of I(domain_id), I(domain_name), I(domain_regex) is required.
    domain_regex:
      type: str
      description:
        - Regular expression matched (C(re.match)) against domain names. Must match exactly one domain.
        - Exactly one of I(domain_id), I(domain_name), I(domain_regex) is required.
    state:
      type: str
      choices: ['present', 'absent']
      default: present
      description:
        - C(present) makes sure that a record exists for every value of I(data), and updates I(ttl) and I(priority) of the existing ones.
        - Records are matched by I(type), I(name) and value. Values which are not there yet are added.
          A name may have several C(A), C(AAAA), C(MX) or C(TXT) records (round robin).
          Other records with the same I(type) and I(name) are kept, unless I(solo=true).
        - C(CNAME) and C(ALIAS) have one value per name, they are matched by I(type) and I(name), and the value is updated.
          The module fails if there are several such records for the name, unless I(solo=true).
        - C(absent) removes the matching records, see I(data).
    solo:
      type: bool
      default: false
      description:
        - Only for I(state=present). Whether the values of I(data) should be the only records of this I(type) and I(name).
        - If C(true), this removes all other records with the same I(type) and I(name). If C(false), the missing values are added
          and the other records are not touched.
        - Records of other types or names are never touched.
    record_id:
      type: str
      description:
        - ID of an existing record. If given, the record is identified by ID, and I(name), I(data), I(ttl), I(priority) are updated.
    type:
      type: str
      choices: ['A', 'AAAA', 'CNAME', 'MX', 'TXT', 'NS', 'SRV', 'CAA', 'ALIAS']
      description:
        - Record type.
        - Required unless I(record_id) is given.
    name:
      type: str
      description:
        - Record name. Use C(@) for the domain itself.
        - The name of C(SRV) record has the form C(_service._proto.name), for example C(_sip._tcp).
        - C(www) and C(www.example.com) are considered equal.
        - Required unless I(record_id) is given.
    data:
      type: raw
      description:
        - Record value, its format depends on I(type). A string is one value (it is not split by commas), a list is several values,
          each of them is a separate record. C(CNAME) and C(ALIAS) take one value.
        - For C(SRV) it's C(weight port target), the priority is set by I(priority). For C(CAA) it's C(flag tag value).
        - Required for I(state=present) unless I(record_id) is given.
        - For I(state=absent) limits removal to records with these values. Without it all records of the I(type) and I(name) are removed.
        - Only one value is allowed together with I(record_id).
    ttl:
      type: int
      description: TTL of the record. Not touched if not specified.
    priority:
      type: int
      description: Priority, used for C(MX) and C(SRV) records only.
"""

RETURN = """
dns_record:
  type: dict
  returned: when I(state=present)
  description: The DNS record. If I(data) is a list, it is the first one, see I(dns_records).
  contains:
    id:
      type: str
      description: A unique identifier of the record.
    domain_id:
      type: str
      description: A unique identifier of the domain the record belongs to.
    type:
      type: str
      description: Record type.
    name:
      type: str
      description: Record name.
    data:
      type: str
      description: Record value.
    priority:
      type: int
      description: Priority, set only for C(MX) and C(SRV) records.
    ttl:
      type: int
      description: TTL of the record.
    created_at:
      type: str
      description: Creation time.
    updated_at:
      type: str
      description: Last update time.
dns_records:
  type: list
  elements: dict
  returned: always
  description:
    - With I(state=present), the records for the values of I(data), in the same order, in the same format as I(dns_record).
    - With I(state=absent), the removed records.
dns_records_removed:
  type: list
  elements: dict
  returned: when I(state=present)
  description: Records removed because of I(solo=true), or because the single value of C(CNAME)/C(ALIAS) was duplicated.
api_url:
    description: URL for the failed request
    returned: on failure
    type: str
status_code:
    description: Status code for the request
    returned: on failure
    type: int
"""

EXAMPLES = """
    - name: Add an A record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data: 192.0.2.10
        ttl: 300

    - name: Add one more A record for the same name, the existing ones are kept (round robin)
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data: 192.0.2.11

    - name: Add several A records at once
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data:
          - 192.0.2.10
          - 192.0.2.11
          - 192.0.2.12

    - name: Make these two the only A records of www, the other ones are removed
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data:
          - 192.0.2.20
          - 192.0.2.21
        solo: true

    - name: Make this one the only A record of www
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data: 192.0.2.30
        solo: true

    - name: Add AAAA records
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: AAAA
        name: www
        data:
          - 2001:db8::10
          - 2001:db8::11
        ttl: 300

    - name: Make this one the only AAAA record of the domain itself
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: AAAA
        name: "@"
        data: 2001:db8::1
        solo: true

    - name: Add MX record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: MX
        name: "@"
        data: mail.example.com
        priority: 10

    - name: Add CNAME record, a different target updates the record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: CNAME
        name: alias
        data: target.example.com
        ttl: 300

    - name: Add ALIAS record for the domain itself
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: ALIAS
        name: "@"
        data: target.example.com

    - name: Add TXT record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: TXT
        name: "@"
        data: "v=spf1 include:_spf.example.com ~all"

    - name: Make this one the only TXT record of _verification
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: TXT
        name: _verification
        data: "verification-code-12345"
        solo: true

    - name: Change TTL of the existing A records, the values are not touched
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data:
          - 192.0.2.10
          - 192.0.2.11
        ttl: 600

    - name: Change the value of a record by its ID
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        record_id: 0a1b2c3d
        data: 192.0.2.50

    - name: Add SRV record, the priority is separate from the data (weight port target)
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: SRV
        name: _sip._tcp
        data: "5 5060 sip.example.com"
        priority: 10

    - name: Add CAA record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: CAA
        name: "@"
        data: '0 issue "letsencrypt.org"'

    - name: Remove one A record, the others are kept
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data: 192.0.2.10
        state: absent

    - name: Remove all A records for www
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        state: absent
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    AUTH_ARGS,
    SCBaseError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsRecord,
)


def main():
    module = AnsibleModule(
        argument_spec={
            **AUTH_ARGS,
            "domain_id": {"type": "str"},
            "domain_name": {"type": "str"},
            "domain_regex": {"type": "str"},
            "state": {
                "type": "str",
                "choices": ["present", "absent"],
                "default": "present",
            },
            "record_id": {"type": "str"},
            "type": {
                "type": "str",
                "choices": [
                    "A",
                    "AAAA",
                    "CNAME",
                    "MX",
                    "TXT",
                    "NS",
                    "SRV",
                    "CAA",
                    "ALIAS",
                ],
            },
            "name": {"type": "str"},
            "data": {"type": "raw"},
            "ttl": {"type": "int"},
            "priority": {"type": "int"},
            "solo": {"type": "bool", "default": False},
        },
        required_one_of=[["domain_id", "domain_name", "domain_regex"]],
        mutually_exclusive=[["domain_id", "domain_name", "domain_regex"]],
        supports_check_mode=True,
    )
    try:
        handler = ScDnsRecord(
            endpoint=module.params["endpoint"],
            token=module.params["token"],
            state=module.params["state"],
            domain_id=module.params["domain_id"],
            domain_name=module.params["domain_name"],
            domain_regex=module.params["domain_regex"],
            record_id=module.params["record_id"],
            record_type=module.params["type"],
            name=module.params["name"],
            data=module.params["data"],
            ttl=module.params["ttl"],
            priority=module.params["priority"],
            solo=module.params["solo"],
            checkmode=module.check_mode,
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
