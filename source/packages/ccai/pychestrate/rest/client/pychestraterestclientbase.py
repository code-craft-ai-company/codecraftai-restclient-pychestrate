"""
    .. module:: pychestraterestclientbase
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Pychestrate REST client base providing API key, bearer token, and mTLS auth.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""


from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

from requests import Response, Session

from ccai.credentials.basecredential import BaseCredential

from ccai.errors.exceptions import ConfigurationError

from ccai.interfaces.schemaobject import SchemaObject

from ccai.restclient.base.aspectsrest import AspectsRest, DEFAULT_REST_ASPECTS
from ccai.restclient.base.restclientbase import RestClientBase


class PychestrateRestClientBase(RestClientBase):
    """
        The :class:`PychestrateRestClientBase` object provides Pychestrate-specific
        authentication logic.

        The Pychestrate REST API supports three security schemes declared in the
        OpenAPI specification:

        * ``pychestrate_session`` -- cookie-based session.  The cookie is issued by
          the HTML login form, which is outside the REST surface (the API has no
          login endpoint), so this client cannot establish it.
        * ``pychestrate_api_key`` -- ``X-Pychestrate-Api-Key`` header.
        * ``pychestrate_mtls`` -- mutual TLS client certificate + key material.

        The active scheme is selected based on the attributes carried by the
        ``BaseCredential`` instance supplied at construction time (see
        :meth:`authenticate`).
    """

    def __init__(self, host: str, credential: BaseCredential, port: Optional[int] = None,
                 scheme: Optional[str] = "https", headers: Optional[Dict[str, str]] = None,
                 verify_certificate: Optional[bool] = None,
                 aspects: AspectsRest = DEFAULT_REST_ASPECTS):
        """
            Initialize the Pychestrate REST client base.

            :param host: Hostname for the REST service.
            :param credential: Credential used for authentication.
            :param port: Optional port for the service.
            :param scheme: URL scheme, default is ``https``.
            :param headers: Optional default headers applied to every request.
            :param verify_certificate: Optional flag to enable or disable TLS verification.
            :param aspects: Default REST aspects.

            :returns: None
        """
        super().__init__(host, credential, port, scheme=scheme, headers=headers,
                         verify_certificate=verify_certificate, aspects=aspects)
        self._headers.setdefault("Accept", "application/json")
        return

    def authenticate(self):
        """
            Authenticate with the Pychestrate service using the provided credential.

            The attributes the credential carries drive the auth scheme selection.  No
            login request is made; the session is only built here.

            * an ``api_key`` attribute selects the ``X-Pychestrate-Api-Key`` scheme.
            * a ``token`` attribute (and no ``api_key``) is sent as a bearer token.
            * ``client_cert`` / ``client_key`` attributes select the mTLS scheme.
            * a credential carrying none of these attributes makes anonymous calls
              (for example a signature-authenticated upload).
            * a ``username`` / ``password`` pair cannot be used: the REST API has no
              password login, so a credential that carries one and none of the
              attributes above is refused instead of being sent anonymously.

            :raises: ConfigurationError if the credential carries a ``username`` and
                     ``password`` and nothing this client can authenticate with.
        """
        credential = self._credential

        session = Session()
        session.verify = self._verify_certificate

        auth_headers = self._build_auth_headers(credential)
        if auth_headers is not None and len(auth_headers) > 0:
            session.headers.update(auth_headers)

        client_cert = getattr(credential, "client_cert", None)
        client_key = getattr(credential, "client_key", None)
        has_client_certificate = client_cert is not None and client_key is not None
        if has_client_certificate:
            session.cert = (client_cert, client_key)

        has_auth_headers = auth_headers is not None and len(auth_headers) > 0
        if not has_auth_headers and not has_client_certificate:
            username = getattr(credential, "username", None)
            password = getattr(credential, "password", None)
            if username is not None and password is not None:
                credential_name = type(credential).__name__
                credential_id = getattr(credential, "identifier", None)
                errmsg = (
                    f"The Pychestrate REST client cannot authenticate with the credential '{credential_id}' "
                    f"({credential_name}): it carries a username and password, and the Pychestrate REST API "
                    "has no password login (the session cookie is issued by the HTML login form, outside the "
                    "REST surface). Supported credentials expose 'api_key' (X-Pychestrate-Api-Key header), "
                    "'token' (bearer token) or 'client_cert' and 'client_key' (mutual TLS); a credential "
                    "carrying none of these and no username/password makes anonymous calls."
                )
                raise ConfigurationError(errmsg)

        self._session = session
        return

    def perform_call(self, *, leaf: str, method: str, params: Union[Dict[str, str], None],
                     body: Union[Dict[str, Any], SchemaObject, None], exp_status: Union[int, List[int]],
                     headers: Optional[Dict[str, str]] = None, context_msg: Optional[str] = None,
                     aspects: Union[AspectsRest, None], **send_options: Any) -> Response:
        """
            Perform a REST call, serializing a :class:`SchemaObject` request body
            into its dictionary form first.

            The generated group methods hand the typed request models straight
            through as ``body``.  ``RestClientBase`` passes ``body`` to
            ``requests`` as the ``json`` payload, and ``requests`` can only
            serialize plain dictionaries, so a typed body has to be converted with
            :meth:`SchemaObject.to_dict` before the call is prepared.  Dictionary
            bodies pass through unchanged.

            :param leaf: API leaf path.
            :param method: HTTP method name.
            :param params: Optional query parameters.
            :param body: Optional request body, either a dictionary or a typed request model.
            :param exp_status: Expected HTTP status codes.
            :param headers: Optional request headers.
            :param context_msg: Optional context message for logging.
            :param aspects: Aspects controlling call behavior.
            :param send_options: Further keyword-only send options of
                                 :meth:`RestClientBase.perform_call` (``data``,
                                 ``allow_redirects``, ``stream``), forwarded unchanged.
                                 Generated raw-body uploads and event-stream calls use them.

            :returns: The :class:`Response` object for the call.
        """
        if isinstance(body, SchemaObject):
            body = body.to_dict()

        resp = super().perform_call(leaf=leaf, method=method, params=params, body=body,
                                    exp_status=exp_status, headers=headers,
                                    context_msg=context_msg, aspects=aspects, **send_options)
        return resp

    def _build_auth_headers(self, credential: BaseCredential) -> Dict[str, str]:
        """
            Build the auth-related headers for the given credential.

            :param credential: The credential used to authenticate.

            :returns: Dictionary of headers to apply to the session.
        """
        headers: Dict[str, str] = {}

        api_key = getattr(credential, "api_key", None)
        if api_key is not None and len(str(api_key)) > 0:
            headers["X-Pychestrate-Api-Key"] = str(api_key)
            return headers

        token_value = getattr(credential, "token", None)
        if token_value is not None and len(str(token_value)) > 0:
            headers["Authorization"] = f"Bearer {token_value}"
            return headers

        return headers
