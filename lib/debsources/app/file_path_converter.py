"""Custom variable type to be used in URLs containing a path to a file.

To represent a path in the content of web pages, percent encoding is
used.  This allows to keep most of the path human-readable, and only
characters outside of those allowed in an URL are displayed under the
form %XY.

To create an URL from a file path, double-percent encoding is used for
non-ascii characters.  This is because URLs are percent-decoded by
gateways before passing down the result to the application through
WSGI.  Using double-percent encoding allows to be safe, and avoids the
gateway to drop bytes that can't be decoded to ASCII or UTF-8.

For example, a file b"hello\xed" can't be decoded to UTF-8.

It will be represented as "hello%ED" in web pages.

It will be represented as "hello%25%ED" in an URL.  When the gateway
receives such an URL, it decodes it to "hello%ED" and passes down this
value through WSGI.  It is then decoded to an utf-8 surrogate-escaped
string, used to create a correct `filepath.Path` object.
"""

import urllib.parse

from werkzeug.routing import PathConverter, ValidationError

from debsources.url import url_decode, url_encode


class FilePathConverter(PathConverter):
    """Convert utf-8 surrogate-escaped strings to URLs and back.

    A Werkzeug converter allows to define custom variable types when
    defining URL routes.
    """

    def to_python(self, value: str) -> str:
        """Decode URL to utf-8 surrogate-escaped string.

        The URL has been percent-decoded once before reaching this code
        (by the gateway, or by Werkzeug itself for the dev server).  An
        attacker can therefore smuggle '..' segments past the front
        server with double percent encoding.  No file or folder of a
        package version can ever be named '..', so any '..' segment in
        the decoded path is a traversal attempt: reject it and let the
        router return a plain 404.
        """
        decoded = url_decode(value)
        if ".." in decoded.split("/"):
            raise ValidationError(f"invalid path: {value}")
        return decoded

    def to_url(self, value: str) -> str:
        """Encode utf-8 surrogate-escaped string to URL.

        Non-ascii characters are percent-encoded twice - see module
        documentation.
        """
        result = ""

        for x in value:
            try:
                x.encode("ascii")
                char = x
            except UnicodeEncodeError:
                char = url_encode(x)
            result += char
        return urllib.parse.quote(result)
