"""Crée les clés des notifications (VAPID) et le mot de passe qui relie GitHub à Supabase.

À lancer soi-même, une fois : .venv/bin/python vapid_keys.py
Les valeurs secrètes passent par le presse-papiers : elles ne sont ni affichées, ni écrites sur le disque.
"""
import base64
import secrets
import subprocess
import sys

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make():
    k = ec.generate_private_key(ec.SECP256R1())
    return b64(k.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)), b64(k.private_numbers().private_value.to_bytes(32, "big"))


def copy(s):
    subprocess.run(["pbcopy"], input=s.encode(), check=True)


def main():
    if sys.platform != "darwin":
        sys.exit("Ce script utilise le presse-papiers de macOS.")
    pub, priv = make()
    print("\n1) Clé publique (elle n'est pas secrète) :\n\n   " + pub)
    print("\n   Supabase, Edge Functions, Secrets : VAPID_PUBLIC_KEY")
    print("   GitHub, Settings, Secrets and variables, Actions, onglet Variables : VAPID_PUBLIC_KEY")
    input("\n   Entrée quand c'est fait. ")
    copy(priv)
    print("\n2) La clé PRIVÉE est dans le presse-papiers (non affichée).")
    print("   Supabase, Edge Functions, Secrets : VAPID_PRIVATE_KEY. Nulle part ailleurs.")
    input("\n   Entrée quand elle est collée. ")
    copy(secrets.token_urlsafe(36))
    print("\n3) Le mot de passe de liaison est dans le presse-papiers (non affiché).")
    print("   Supabase, Edge Functions, Secrets : ALERT_SECRET")
    print("   GitHub, Actions, onglet Secrets : ALERT_SECRET (même valeur)")
    input("\n   Entrée quand il est collé aux deux endroits. ")
    copy("")
    print("\nTerminé, presse-papiers vidé. En cas d'erreur, relancer le script et remplacer toutes les valeurs.")


if __name__ == "__main__":
    main()
