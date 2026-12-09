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
        - C(present) creates the record, or updates I(ttl) and I(priority) of the matching one.
        - Records are matched by I(type), I(name) and I(data), so a different value adds one more record (round robin).
          C(CNAME) and C(ALIAS) have one value per name, they are matched by I(type) and I(name), and the value is updated.
          The module fails if there are several such records for the name.
        - C(absent) removes all matching records.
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
        - C(www) and C(www.example.com) are considered equal. The API requires names within the domain, the module sends the full name.
        - Required unless I(record_id) is given.
    data:
      type: str
      description:
        - Record value, its format depends on I(type).
        - For C(SRV) it's C(priority weight port target), for C(CAA) it's C(flag tag value).
        - Required for I(state=present) unless I(record_id) is given.
        - For I(state=absent) limits removal to records with this value.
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
  description: The DNS record.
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
  returned: when I(state=absent)
  description: Removed records.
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
    - name: Add A record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: A
        name: www
        data: 192.0.2.10
        ttl: 300

    - name: Add MX record
      serverscom.sc_api.dns_record:
        token: "{{ api_token }}"
        domain_name: example.com
        type: MX
        name: "@"
        data: mail.example.com
        priority: 10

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
            "data": {"type": "str"},
            "ttl": {"type": "int"},
            "priority": {"type": "int"},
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
            checkmode=module.check_mode,
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
