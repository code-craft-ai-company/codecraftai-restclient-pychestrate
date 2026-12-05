"""
    .. module:: test_p20f_generator_regressions
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Regression tests for the generator-rooted defects fixed by
        regenerating the client with codecraftai-restclient-base 1.3.0
        (MYT-099, MYT-237, MYT-450, MYT-451).

    Every test injects a :class:`FakeSession` as the client's ``_session`` and
    asserts what the regenerated group method put on the wire.  No network is
    touched.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

from typing import Optional

import inspect

from requests import Response

from ccai import testbase

from ccai.credentials.basecredential import BaseCredential

from ccai.pychestrate.rest.client.pychestraterestclient import PychestrateRestClient

from testbase.testshared.fakesession import FakeSession


HOST = "pychestrate.invalid"


class _ApiKeyCredential(BaseCredential):
    """
        Credential selecting the ``X-Pychestrate-Api-Key`` scheme.
    """

    def __init__(self, api_key: str):
        super().__init__(identifier="api-key", categories=["rest"])
        self.api_key = api_key
        return


def _make_client(session: FakeSession) -> PychestrateRestClient:
    """
        Builds a client whose session is the given fake session.
    """
    client = PychestrateRestClient(host=HOST, credential=_ApiKeyCredential(api_key="key-1"))
    client._session = session
    return client


def test_myt099_calls_carry_the_api_v1_base_path():
    """
        Every call goes below the spec's server base path ``/api/v1``.
    """
    session = FakeSession([(200, {"items": [], "next_cursor": None}, None)])
    client = _make_client(session)

    client.artifacts.artifacts_list_for_run("run-1")

    path = session.calls[0].path
    testbase.assert_equal(path, "/api/v1/runs/run-1/artifacts")
    return


def test_myt099_constructor_forwards_headers_and_verify_certificate():
    """
        The generated constructor accepts and forwards the base class's
        ``headers`` and ``verify_certificate`` arguments.
    """
    client = PychestrateRestClient(host=HOST, credential=_ApiKeyCredential(api_key="k"),
                                   headers={"X-Trace": "1"}, verify_certificate=False)

    testbase.assert_equal(client._verify_certificate, False)
    testbase.assert_equal(client._headers.get("X-Trace"), "1")
    return


def test_myt237_dot_segments_in_the_artifact_path_are_rejected_before_sending():
    """
        An artifact path with ``..`` segments cannot climb out of the run's
        artifact tree: it is rejected with ``ValueError`` and nothing is sent.
    """
    session = FakeSession([(200, {"path": "x", "size": 1}, None)])
    client = _make_client(session)

    error: Optional[BaseException] = None
    try:
        client.artifacts.artifacts_get_entry("run-1", "../../../secrets/prod?x=")
    except ValueError as verr:
        error = verr

    testbase.assert_true(error is not None, "a '..' artifact path segment was not rejected")
    testbase.assert_equal(len(session.calls), 0)
    return


def test_myt237_artifact_path_is_encoded_per_segment():
    """
        ``artifact_path`` keeps its ``/`` separators, while ``#`` and ``?`` in a
        segment are percent-encoded instead of starting a fragment or a query.
    """
    session = FakeSession([(200, {"path": "logs/out#1.txt", "size": 1}, None)])
    client = _make_client(session)

    client.artifacts.artifacts_get_entry("run-1", "logs/out#1?.txt")

    call = session.calls[0]
    testbase.assert_equal(call.path, "/api/v1/runs/run-1/artifacts/logs/out%231%3F.txt")
    testbase.assert_equal(call.params, {})
    return


def test_myt237_single_segment_path_parameter_cannot_add_segments():
    """
        A path parameter that is not multi-segment keeps a ``/`` in its value
        inside its own segment.
    """
    session = FakeSession([(200, {"items": [], "next_cursor": None}, None)])
    client = _make_client(session)

    client.artifacts.artifacts_list_for_run("run-1/../admin")

    testbase.assert_equal(session.calls[0].path, "/api/v1/runs/run-1%2F..%2Fadmin/artifacts")
    return


def test_myt450_local_upload_sends_the_artifact_bytes_raw():
    """
        ``artifacts_local_upload`` takes the artifact bytes as ``data`` and sends
        them as-is with the spec's ``application/octet-stream`` media type,
        through the client base's ``perform_call`` override.
    """
    session = FakeSession([(201, {"path": "logs/out.txt", "size": 5}, None)])
    client = _make_client(session)

    params = inspect.signature(client.results.artifacts_local_upload).parameters
    testbase.assert_true("data" in params, f"no data parameter: {list(params)}")

    client.results.artifacts_local_upload("run-1", "logs/out.txt", 1767225600, "sig", data=b"hello")

    call = session.calls[0]
    testbase.assert_equal(call.method, "PUT")
    testbase.assert_equal(call.body, b"hello")
    testbase.assert_equal(call.headers.get("Content-Type"), "application/octet-stream")
    return


def test_myt451_subscribe_events_streams_and_is_not_parsed_as_json():
    """
        ``runs_subscribe_events`` asks for ``text/event-stream``, sends with
        ``stream=True`` and returns the open streaming response instead of
        parsing the event stream as JSON.
    """
    sse = b"event: run.state\ndata: {\"state\": \"running\"}\n\n"
    session = FakeSession([(200, sse, {"Content-Type": "text/event-stream"})])
    client = _make_client(session)

    result = client.runs.runs_subscribe_events("run-1")

    call = session.calls[0]
    testbase.assert_true(isinstance(result, Response), f"returned {type(result).__name__}")
    testbase.assert_equal(result.content, sse)
    testbase.assert_true("text/event-stream" in call.headers.get("Accept", ""))
    testbase.assert_equal(call.send_kwargs.get("stream"), True)
    return
