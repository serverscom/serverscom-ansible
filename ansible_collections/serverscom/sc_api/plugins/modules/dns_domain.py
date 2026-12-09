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
module: dns_domain
version_added: "1.3.0"
author: "Pavel Krasheninnikov (@krav)"
short_description: Manage DNS domains
description: >
    Create or delete a DNS domain in an idempotent way. Only labels of an existing domain can be changed.

extends_documentation_fragment: serverscom.sc_api.api_auth

options:
    state:
      type: str
      choices: ['present', 'absent']
      default: present
      description:
        - C(present) creates the domain if it doesn't exist and updates its labels.
        - C(absent) removes the domain together with all its records.
    name:
      type: str
      description:
        - Name of the domain.
        - Required to create a domain. For I(state=absent) either I(name) or I(domain_id) is required.
    domain_id:
      type: str
      description:
        - ID of the domain. Can be used instead of I(name) to find an existing domain.
    email:
      type: str
      description:
        - Administrator email address (stored in the SOA record).
        - Required to create a domain. Can't be changed for an existing domain, the module fails if it differs.
    ttl:
      type: int
      description:
        - Default TTL of the domain records.
        - Can't be changed for an existing domain, the module fails if it differs.
    labels:
      type: dict
      description:
        - Labels of the domain. Replace the existing labels if they differ.
        - If not specified, labels are not touched.
"""

RETURN = """
dns_domain:
  type: dict
  returned: when I(state=present)
  description: DNS domain.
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
    - name: Create a DNS domain
      serverscom.sc_api.dns_domain:
        token: "{{ api_token }}"
        name: example.com
        email: admin@example.com
        ttl: 3600
        labels:
          env: prod

    - name: Remove the domain with all its records
      serverscom.sc_api.dns_domain:
        token: "{{ api_token }}"
        name: example.com
        state: absent
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    AUTH_ARGS,
    SCBaseError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsDomain,
)


def main():
    module = AnsibleModule(
        argument_spec={
            **AUTH_ARGS,
            "state": {
                "type": "str",
                "choices": ["present", "absent"],
                "default": "present",
            },
            "name": {"type": "str"},
            "domain_id": {"type": "str"},
            "email": {"type": "str"},
            "ttl": {"type": "int"},
            "labels": {"type": "dict"},
        },
        required_one_of=[["name", "domain_id"]],
        supports_check_mode=True,
    )
    try:
        handler = ScDnsDomain(
            endpoint=module.params["endpoint"],
            token=module.params["token"],
            state=module.params["state"],
            name=module.params["name"],
            domain_id=module.params["domain_id"],
            email=module.params["email"],
            ttl=module.params["ttl"],
            labels=module.params["labels"],
            checkmode=module.check_mode,
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
