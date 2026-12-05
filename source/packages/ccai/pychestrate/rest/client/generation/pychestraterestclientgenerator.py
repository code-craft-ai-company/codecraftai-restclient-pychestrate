"""
    .. module:: pychestraterestclientgenerator
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Pychestrate REST client generator with project-specific configuration.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

from __future__ import annotations

import os

from ccai.restclient.base.restclientgenerator import RestClientGenerator

from ccai.pychestrate.rest.client.pychestraterestclientbase import PychestrateRestClientBase


class PychestrateRestClientGenerator(RestClientGenerator):
    """
        Pychestrate REST client generator.

        The base ``RestClientGenerator`` emits schema modules into a sibling
        directory named ``schemas/`` next to the generated ``groups/`` directory.
        This subclass renames that directory to ``models/`` to match the
        convention preferred by the Pychestrate consumer, while leaving the
        rest of the generator behaviour identical.
    """

    REST_CLIENT_BASE_CLASS = PychestrateRestClientBase

    CLIENT_MODULE_ROOT = "ccai.pychestrate.rest.client"
    SCHEMA_MODULE_ROOT = "ccai.pychestrate.rest.client.models"
    GROUP_MODULE_ROOT = "ccai.pychestrate.rest.client.groups"

    # Schema modules are written to 'models/' instead of the base generator's 'schemas/'.
    SCHEMAS_DIRNAME = "models"

    # The artifact path is a '/'-separated path inside the run's artifact tree.  It is percent-encoded
    # per segment, and '.' / '..' segments are rejected; every other path parameter is one segment.
    MULTI_SEGMENT_PARAMETER_NAMES = ("artifact_path",)


def pychestrate_rest_client_generator_main():
    """
        Entry point used to generate the Pychestrate REST client code from the
        OpenAPI specification embedded in this package.
    """
    this_file = __file__
    this_dir = os.path.dirname(this_file)
    client_root = os.path.dirname(this_dir)

    specs_dir = os.path.join(this_dir, "specs")
    openapi_specfile = os.path.join(specs_dir, "pychestrate.yaml")

    if not os.path.exists(openapi_specfile):
        errmsg_lines = [
            "Pychestrate OpenAPI spec file not found.",
            f"    EXPECTED: {openapi_specfile}",
            "    Refresh the spec by copying it from pychestrate-service:",
            "        pychestrate-service/specs/openapi/pychestrate.yaml",
        ]
        errmsg = os.linesep.join(errmsg_lines)
        raise FileNotFoundError(errmsg)

    generator = PychestrateRestClientGenerator(
        openapi_spec_file=openapi_specfile,
        clients_root=client_root,
        client_class_name="PychestrateRestClient",
    )
    generator.generate()
    return


if __name__ == "__main__":
    pychestrate_rest_client_generator_main()
