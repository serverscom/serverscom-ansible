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
module: dns_delegation_data_info
version_added: "1.3.0"
author: "Pavel Krasheninnikov (@krav)"
short_description: Get DNS delegation data
description: >
    Returns the Servers.com name servers and the TXT record value needed to verify a domain.

extends_documentation_fragment: serverscom.sc_api.api_auth

"""

RETURN = """
dns_delegation_data:
  type: dict
  returned: on success
  description: Delegation data.
  contains:
    nameservers:
      type: list
      elements: str
      description: Servers.com name servers a domain should be delegated to.
    required_txt:
      type: str
      description: TXT record value used to verify ownership of a domain.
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
    - name: Get name servers and verification TXT
      serverscom.sc_api.dns_delegation_data_info:
        token: "{{ api_token }}"
      register: result
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.serverscom.sc_api.plugins.module_utils.modules import (
    AUTH_ARGS,
    SCBaseError,
)
from ansible_collections.serverscom.sc_api.plugins.module_utils.dns import (
    ScDnsDelegationDataInfo,
)


def main():
    module = AnsibleModule(
        argument_spec={**AUTH_ARGS},
        supports_check_mode=True,
    )
    try:
        handler = ScDnsDelegationDataInfo(
            endpoint=module.params["endpoint"],
            token=module.params["token"],
        )
        module.exit_json(**handler.run())
    except SCBaseError as e:
        module.fail_json(**e.fail())


if __name__ == "__main__":
    main()
