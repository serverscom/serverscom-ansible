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
module: dns_records_info
version_added: "1.3.0"
author: "Pavel Krasheninnikov (@krav)"
short_description: List DNS records of a domain
description: >
    Returns DNS records of a domain, optionally filtered by type and name.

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
    type:
      type: str
      choices: ['A', 'AAAA', 'CNAME', 'MX', 'TXT', 'NS', 'SRV', 'CAA', 'ALIAS', 'SOA', 'PTR']
      description: Return only records of this type.
    name:
      type: str
      description:
        - Return only records with this name.
        - C(@), C(www) and C(www.example.com) forms are all accepted.
"""

RETURN = """
dns_domain_id:
  type: str
  returned: on success
  description: ID of the resolved domain.
dns_records:
  type: list
  elements: dict
  returned: on success
  description: List of DNS records.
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
    - name: List all records of the domain
      serverscom.sc_api.dns_records_info:
        token: "{{ api_token }}"
        domain_name: example.com
      register: result

    - name: List MX records
      serverscom.sc_api.dns_records_info:
        token: "{{ api_token }}"
        domain_name: example.com
        type: MX
      register: result
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    AUTH_ARGS,
    SCBaseError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsRecordsInfo,
)


def main():
    module = AnsibleModule(
        argument_spec={
            **AUTH_ARGS,
            "domain_id": {"type": "str"},
            "domain_name": {"type": "str"},
            "domain_regex": {"type": "str"},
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
                    "SOA",
                    "PTR",
                ],
            },
            "name": {"type": "str"},
        },
        required_one_of=[["domain_id", "domain_name", "domain_regex"]],
        mutually_exclusive=[["domain_id", "domain_name", "domain_regex"]],
        supports_check_mode=True,
    )
    try:
        handler = ScDnsRecordsInfo(
            endpoint=module.params["endpoint"],
            token=module.params["token"],
            domain_id=module.params["domain_id"],
            domain_name=module.params["domain_name"],
            domain_regex=module.params["domain_regex"],
            record_type=module.params["type"],
            name=module.params["name"],
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
