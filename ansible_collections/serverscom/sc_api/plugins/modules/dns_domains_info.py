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
module: dns_domains_info
version_added: "1.3.0"
author: "Pavel Krasheninnikov (@krav)"
short_description: List DNS domains
description: >
    Returns a list of DNS domains, optionally filtered.

extends_documentation_fragment: serverscom.sc_api.api_auth

options:
    search_pattern:
      type: str
      description: Return only domains with the value in their name.
    label_selector:
      type: str
      description:
        - Filter domains by labels.
        - More info at https://developers.servers.com/api-documentation/v1/#section/Labels/Labels-selector
    delegation_status:
      type: str
      choices: ['delegated', 'verified', 'undelegated']
      description: Return only domains with this delegation status.
"""

RETURN = """
dns_domains:
  type: list
  elements: dict
  returned: on success
  description: List of DNS domains (empty if nothing found).
  contains:
    id:
      type: str
      description: A unique identifier of the domain.
    name:
      type: str
      description: Name of the domain.
    email:
      type: str
      description: Administrator email address, stored in the SOA record.
    ttl:
      type: int
      description: Default TTL of the domain records.
    delegation_status:
      type: str
      description: One of C(delegated), C(verified), C(undelegated).
    unpublish_date:
      type: str
      description: When the domain will be unpublished if delegation or verification isn't restored, or C(null).
    labels:
      type: dict
      description: Labels of the domain.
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
    - name: List all DNS domains
      serverscom.sc_api.dns_domains_info:
        token: "{{ api_token }}"
      register: result

    - name: List delegated domains of production
      serverscom.sc_api.dns_domains_info:
        token: "{{ api_token }}"
        delegation_status: delegated
        label_selector: "env==prod"
      register: result
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    AUTH_ARGS,
    SCBaseError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsDomainsInfo,
)


def main():
    module = AnsibleModule(
        argument_spec={
            **AUTH_ARGS,
            "search_pattern": {"type": "str"},
            "label_selector": {"type": "str"},
            "delegation_status": {
                "type": "str",
                "choices": ["delegated", "verified", "undelegated"],
            },
        },
        supports_check_mode=True,
    )
    try:
        handler = ScDnsDomainsInfo(
            endpoint=module.params["endpoint"],
            token=module.params["token"],
            search_pattern=module.params["search_pattern"],
            label_selector=module.params["label_selector"],
            delegation_status=module.params["delegation_status"],
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
