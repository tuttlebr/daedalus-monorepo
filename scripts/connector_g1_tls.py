"""Create a private, single-host TLS identity with a one-year lifetime.

Pin the SHA-256 of the CA PEM in the release inventory. The CA signing key
exists only during creation. Rotation creates a new directory and trust pin.
"""

import hashlib
import ipaddress
import os
import re
import stat
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

PEM = serialization.Encoding.PEM


def _check(condition):
    if not condition:
        raise ValueError("Invalid connector TLS identity or file permissions.")


def _dns(host):
    _check(
        isinstance(host, str)
        and 0 < len(host) <= 253
        and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in host.split(".")
        )
    )
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return x509.SubjectAlternativeName([x509.DNSName(host)])
    raise ValueError("Use a DNS hostname for the receiver.")


def _directory(path):
    info = path.lstat()
    _check(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid())
    _check(not info.st_mode & 0o077)


def _private(key):
    return key.private_bytes(
        PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )


def _read(path):
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        info = os.fstat(f.fileno())
        _check(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid())
        _check(
            info.st_nlink == 1 and not info.st_mode & 0o077 and info.st_size <= 16384
        )
        return f.read(16385)


def create(root, host):
    """Return the CA digest. Never replace an existing identity."""
    san = _dns(host)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    server_key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(UTC)
    issuer = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Connector CA")])
    template = (
        x509.CertificateBuilder()
        .issuer_name(issuer)
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            False,
        )
    )

    def certificate(key, is_ca):
        public = key.public_key()
        builder = (
            template.subject_name(issuer if is_ca else x509.Name([]))
            .serial_number(x509.random_serial_number())
            .public_key(public)
            .add_extension(x509.BasicConstraints(is_ca, 0 if is_ca else None), True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=not is_ca,
                    key_cert_sign=is_ca,
                    crl_sign=is_ca,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    encipher_only=False,
                    decipher_only=False,
                ),
                True,
            )
        )
        if not is_ca:
            builder = builder.add_extension(san, True).add_extension(
                x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), False
            )
        return builder.sign(ca_key, hashes.SHA256()).public_bytes(PEM)

    ca, leaf = certificate(ca_key, True), certificate(server_key, False)
    digest = hashlib.sha256(ca).hexdigest()
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    _directory(root)
    target = root / digest
    target.mkdir(mode=0o700)
    for name, data in (
        ("ca.crt", ca),
        ("tls.crt", leaf),
        ("tls.key", _private(server_key)),
    ):
        fd = os.open(target / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(data)
    return digest


def _validity(cert):
    # cryptography 41 exposes only naive UTC timestamps.
    if hasattr(cert, "not_valid_before_utc"):
        return cert.not_valid_before_utc, cert.not_valid_after_utc
    return cert.not_valid_before.replace(tzinfo=UTC), cert.not_valid_after.replace(
        tzinfo=UTC
    )


def load(root, host, ca_sha256):
    """Validate the trust pin, chain, exact DNS name and leaf key before use."""
    san = _dns(host)
    _check(re.fullmatch("[0-9a-f]{64}", ca_sha256))
    _directory(root)
    target = root / ca_sha256
    _directory(target)
    ca_bytes, leaf_bytes, key_bytes = (
        _read(target / name) for name in ("ca.crt", "tls.crt", "tls.key")
    )
    _check(hashlib.sha256(ca_bytes).hexdigest() == ca_sha256)
    ca, leaf = map(x509.load_pem_x509_certificate, (ca_bytes, leaf_bytes))
    _check(ca.public_bytes(PEM) == ca_bytes and leaf.public_bytes(PEM) == leaf_bytes)
    try:
        ca.verify_directly_issued_by(ca)
        leaf.verify_directly_issued_by(ca)
    except InvalidSignature as exc:
        raise ValueError("Invalid receiver certificate chain.") from exc
    now = datetime.now(UTC)
    for cert, is_ca in ((ca, True), (leaf, False)):
        start, end = _validity(cert)
        _check(start <= now < end)
        _check(
            cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
            == is_ca
        )
        usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
        _check(usage.key_cert_sign == is_ca and usage.digital_signature != is_ca)
    _check(
        leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        == san
    )
    eku = leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    _check(list(eku) == [x509.ExtendedKeyUsageOID.SERVER_AUTH])
    private = serialization.load_pem_private_key(key_bytes, password=None)
    _check(
        isinstance(private, ec.EllipticCurvePrivateKey)
        and _private(private) == key_bytes
    )
    _check(private.public_key().public_numbers() == leaf.public_key().public_numbers())
    return ca_bytes, leaf_bytes, key_bytes
