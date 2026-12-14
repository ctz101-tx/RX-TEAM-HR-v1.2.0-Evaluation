#!/usr/bin/env python3
"""Offline perpetual-license issuer/verifier. Keep the private key offline."""
import argparse, base64, json, sys
from datetime import date
from pathlib import Path


def canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load_crypto():
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        return hashes, serialization, padding, rsa
    except ImportError:
        raise SystemExit("Install cryptography first: python -m pip install cryptography")


def main():
    parser = argparse.ArgumentParser(description="RX-TEAM HR perpetual offline license tool")
    sub = parser.add_subparsers(dest="command", required=True)
    key = sub.add_parser("keygen"); key.add_argument("--private", default="rx-license-private.pem"); key.add_argument("--public", default="rx-license-public.pem")
    issue = sub.add_parser("issue"); issue.add_argument("--private", required=True); issue.add_argument("--customer", required=True); issue.add_argument("--company", required=True); issue.add_argument("--seats", required=True, type=int); issue.add_argument("--license-id", required=True); issue.add_argument("--output", default="license.rxlic")
    verify = sub.add_parser("verify"); verify.add_argument("--public", required=True); verify.add_argument("--license", required=True)
    args = parser.parse_args(); hashes, serialization, padding, rsa = load_crypto()
    if args.command == "keygen":
        private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        Path(args.private).write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        Path(args.public).write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
        print("Created key pair. Store the private key offline; never ship it to customers.")
    elif args.command == "issue":
        if args.seats < 1: raise SystemExit("--seats must be at least 1")
        private = serialization.load_pem_private_key(Path(args.private).read_bytes(), password=None)
        payload = {"product":"RX-TEAM HR", "license_id":args.license_id, "customer":args.customer, "licensed_company":args.company, "seats":args.seats, "license_type":"perpetual", "issued_on":date.today().isoformat(), "maintenance":"optional-separate-contract", "version_scope":"major-version-as-stated-in-contract"}
        signature = private.sign(canonical(payload), padding.PKCS1v15(), hashes.SHA256())
        Path(args.output).write_text(json.dumps({"payload":payload,"signature":base64.b64encode(signature).decode("ascii")}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Issued perpetual license: {args.output}")
    else:
        public = serialization.load_pem_public_key(Path(args.public).read_bytes())
        envelope = json.loads(Path(args.license).read_text(encoding="utf-8"))
        public.verify(base64.b64decode(envelope["signature"]), canonical(envelope["payload"]), padding.PKCS1v15(), hashes.SHA256())
        print(json.dumps({"signature":"valid","payload":envelope["payload"]}, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
