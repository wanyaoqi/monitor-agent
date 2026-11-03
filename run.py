#!/usr/bin/env python3
"""Launch playbook.yaml against the given hosts."""

import argparse
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PLAYBOOK = ROOT / "playbook.yaml"
DEFAULT_CONFIG = ROOT / "config.yaml"


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Run the monitor-agent playbook on the given hosts.",
    )
    parser.add_argument(
        "hosts",
        nargs="+",
        metavar="HOST",
        help="host IP or name to configure",
    )
    parser.add_argument(
        "--ssh-port",
        default=22,
        type=int,
        help="SSH port (default: 22)",
    )
    parser.add_argument(
        "--ssh-user",
        default="root",
        help="SSH login account (default: root)",
    )
    parser.add_argument(
        "--ssh-key",
        type=Path,
        help="private key for key-based SSH login",
    )
    parser.add_argument(
        "--ssh-password",
        help="SSH password; do not combine with --ssh-key",
    )
    parser.add_argument(
        "--server-type",
        choices=("guest", "baremetal"),
        default="guest",
        help="playbook server type (default: guest)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Ansible extra-vars file (default: config.yaml next to run.py)",
    )
    args = parser.parse_args(argv)
    if args.ssh_key and args.ssh_password:
        parser.error("--ssh-key and --ssh-password are mutually exclusive")
    if args.ssh_key and not args.ssh_key.is_file():
        parser.error("SSH private key not found: %s" % args.ssh_key)
    if not args.config.is_file():
        parser.error("config file not found: %s" % args.config)
    return args


def inventory_line(host, args):
    fields = [
        host,
        "ansible_host=%s" % host,
        "ansible_port=%s" % args.ssh_port,
        "ansible_user=%s" % args.ssh_user,
        "ansible_ssh_common_args=%s" % shlex.quote("-o StrictHostKeyChecking=accept-new"),
    ]
    if args.ssh_key:
        fields.append("ansible_ssh_private_key_file=%s" % shlex.quote(str(args.ssh_key)))
    if args.ssh_password:
        fields.append("ansible_password=%s" % shlex.quote(args.ssh_password))
    return " ".join(fields)


def write_inventory(inventory, args):
    lines = ["[all]"]
    for host in args.hosts:
        lines.append(inventory_line(host, args))
    inventory.write("\n".join(lines) + "\n")
    inventory.flush()


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    with tempfile.NamedTemporaryFile(mode="w", prefix="monitor-agent-", suffix=".ini") as inventory:
        write_inventory(inventory, args)
        command = [
            "ansible-playbook",
            "-i",
            inventory.name,
            "-e",
            "@%s" % args.config,
            "-e",
            "server_type=%s" % args.server_type,
            str(PLAYBOOK),
        ]
        completed = subprocess.run(command, cwd=str(ROOT))
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
